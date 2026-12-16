"""Ask the city (#4059): the question a reader can send a government about a number it hasn't published.

``GET  /api/city-questions?topic=&state=&city=``   the question, where to send it, and whether someone asked lately
``POST /api/city-questions/asked``                 a reader opened the question; keeps a date and a count, no identity
``POST /api/city-questions/replies``               the reply a reader got, kept as ``pending`` and never served

The site never contacts a government: the reader's own email or phone app does (AGENTS.md, "Contact"). Only an address
the government or its league publishes is offered; a missing one is null, never guessed. A reply comes from someone we
can't identify, so it waits for the review queue (#4060). Email addresses and phone numbers are taken out of it before
it is stored. Design: ``web_docs/docs/development/ask-the-city.md``.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from api.models import CityQuestionAsk, CityQuestionReply
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/api/city-questions", tags=["city-questions"])
tracer = trace.get_tracer(__name__)

#: How long a place counts as "asked lately", so a city isn't sent the same question again and again.
ASKED_DAYS = 14
RENTALS = "short-term-rentals"
Topic = Literal["short-term-rentals"]
#: ``license_count``: the place's caps are known, the number in use isn't. ``license_rules``: its law isn't read yet.
QuestionKey = Literal["license_count", "license_rules"]
_JURISDICTION_ID = r"^[a-z0-9][a-z0-9_-]{0,80}_[0-9]{2,12}$"

_EMAIL = re.compile(r"[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9.-]{1,255}")
#: Ten digits with or without separators, or a local 555-0100. Not a date, a year range or digits inside a link.
_PHONE = re.compile(r"(?<![\w/-])(?:(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}|\d{3}[.-]\d{4})(?![\w-])")
#: Replies waiting for one place. More than this adds nothing, and a flood would bury the real ones.
MAX_WAITING = 5


class CityQuestion(BaseModel):
    key: QuestionKey
    subject: str
    body: str
    #: The same question to read out on the phone.
    script: str


class CityContact(BaseModel):
    email: str | None = None
    phone: str | None = None
    #: The page the email or phone was copied from.
    source_url: str | None = None
    website_url: str | None = None


class CityQuestionOut(BaseModel):
    #: False when there is nothing to ask: an unknown place, or every number is already published.
    available: bool = False
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    question: CityQuestion | None = None
    contact: CityContact | None = None
    #: Bare ISO date someone last opened this question, within ``ASKED_DAYS``; null otherwise.
    last_asked_on: str | None = None
    #: A reader has sent a reply that is waiting to be checked.
    has_pending_reply: bool = False


class _About(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Topic
    jurisdiction_id: str = Field(..., pattern=_JURISDICTION_ID)
    question_key: QuestionKey


class AskedIn(_About):
    method: Literal["email", "call", "copy"]


class ReplyIn(_About):
    reply_text: str = Field(..., min_length=2, max_length=5000)
    source_url: str | None = Field(None, max_length=1000)
    replied_on: date | None = None

    @field_validator("reply_text")
    @classmethod
    def _says_something(cls, v: str) -> str:
        if len(v.strip()) < 2:
            raise ValueError("the reply is empty")
        return v.strip()

    @field_validator("source_url")
    @classmethod
    def _web_link(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if v and not re.match(r"https?://[^\s<>\"]+$", v, re.IGNORECASE):
            raise ValueError("the link must start with http:// or https://")
        v = v.split("#", 1)[0]
        if "@" in v or "%40" in v:  # an email address in the link: keep the page, drop the rest
            v = v.split("?", 1)[0]
            if "@" in v or "%40" in v:
                raise ValueError("the link holds an email address")
        return v or None

    @field_validator("replied_on")
    @classmethod
    def _not_in_the_future(cls, v: date | None) -> date | None:
        # A day of slack: the reader's evening can be tomorrow in UTC.
        if v and v > datetime.now(UTC).date() + timedelta(days=1):
            raise ValueError("the reply date is in the future")
        return v


class ReplyOut(BaseModel):
    stored: bool


def without_contact_details(text: str) -> str:
    """The reply without email addresses or phone numbers: the number asked for is all we need."""
    return _PHONE.sub("[phone removed]", _EMAIL.sub("[email removed]", text))


# The places a name fits in a state, as official_contacts matches it.
_PLACE_SQL = """
    SELECT jurisdiction_id, name, website_url, jurisdiction_type
    FROM jurisdictions
    WHERE state_code = $1 AND jurisdiction_type IN ('city', 'town', 'municipality')
      AND lower(name) IN (lower($2), lower($2) || ' city', lower($2) || ' town', lower($2) || ' village')
    ORDER BY (jurisdiction_type = 'city') DESC, jurisdiction_id
    LIMIT 10
"""
_CAPS_SQL = """
    SELECT DISTINCT area_label, license_cap, license_cap_scope, license_count, sort_order
    FROM place_law_area
    WHERE topic_slug = $1 AND jurisdiction_id = $2 AND license_cap IS NOT NULL
    ORDER BY sort_order
"""
_TOPIC_CONTACT_SQL = "SELECT email, phone, source_url FROM place_topic_contact WHERE topic_slug = $1 AND jurisdiction_id = $2"
_OFFICE_SQL = "SELECT email, phone, source_url FROM jurisdiction_contact WHERE jurisdiction_id = $1 LIMIT 1"


def one_place(rows: list[Any]) -> Any | None:
    """The place a name means: the only match, or the only city among them (Duluth is a city and a township in
    Minnesota). Otherwise none, because we can't tell which government to ask."""
    cities = [r for r in rows if r["jurisdiction_type"] == "city"]
    found = rows if len(rows) == 1 else cities
    return found[0] if len(found) == 1 else None


async def _rows(conn: Any, sql: str, *args: Any) -> list[Any] | None:
    """The rows, or ``None`` while the relation isn't published here yet."""
    try:
        return list(await conn.fetch(sql, *args))
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
        logger.info("a relation city-questions reads is not published yet")
        return None


def build_question(place: str, caps: list[Any]) -> CityQuestion | None:
    """The question for a place: the count under each cap we know, or the basics where we don't know its law.
    None when every cap already has a published count."""
    missing = [c for c in caps if c["license_count"] is None]
    if caps and not missing:
        return None
    close = "Is this published anywhere we could check it regularly?"
    if missing:
        ask = "How many active short-term rental licenses count toward each of these limits today?"
        items = [f"{c['area_label']}: limit of {c['license_cap']:,}, for {c['license_cap_scope']}" for c in missing]
        extra = "Please leave out any license that doesn't count toward a limit, or list those separately."
        spoken = "; and ".join(f"{c['area_label']}, where the limit is {c['license_cap']:,}" for c in missing)
        script = f"How many active short-term rental licenses count toward the limit in each of these areas today: {spoken}?"
        key = "license_count"
    else:
        ask = "I have a few questions about short-term rentals, such as Airbnb and Vrbo homes:"
        items = [
            "Does a home need a license or permit to be a short-term rental?",
            "Is there a limit on how many are allowed, or on where they can be?",
            "How many active short-term rental licenses or permits are there today?",
        ]
        extra = None
        script = (
            "Does a home need a license to be a short-term rental, like an Airbnb? Is there a limit on how many are "
            "allowed? And how many are active today?"
        )
        key = "license_rules"
    body = "\n".join(
        ["Hello,", "", ask, "", *[f"{i}. {t}" for i, t in enumerate(items, 1)], "", *([extra, ""] if extra else []), close, "", "Thank you,", "[your name]"]
    )
    return CityQuestion(
        key=key,
        subject=f"Short-term rental licenses in {place}",
        body=body,
        script=f"Hello, I have a question about short-term rentals in {place}. {script} {close} Thank you.",
    )


def _clean(v: Any) -> str | None:
    return (str(v).strip() or None) if v is not None else None


def pick_contact(topic: list[Any] | None, office: list[Any] | None, website_url: Any) -> CityContact:
    """The topic's own office where we hold it, else city hall. Both fields come from one source, so it can be cited."""
    for rows in (topic, office):
        if rows and (_clean(rows[0]["email"]) or _clean(rows[0]["phone"])):
            r = rows[0]
            return CityContact(email=_clean(r["email"]), phone=_clean(r["phone"]), source_url=_clean(r["source_url"]), website_url=_clean(website_url))
    return CityContact(website_url=_clean(website_url))


def _open_session() -> Session:
    """A session on the API's own database (patched in tests)."""
    from api.database import SessionLocal

    return SessionLocal()


def _today() -> date:
    return datetime.now(UTC).date()


def _status(topic: str, jurisdiction_id: str, key: str) -> tuple[str | None, bool]:
    """When the question was last opened (if lately) and whether a reply is waiting."""
    with _open_session() as db:
        ask = db.get(CityQuestionAsk, (jurisdiction_id, topic, key))
        lately = ask is not None and ask.last_asked_on >= _today() - timedelta(days=ASKED_DAYS)
        pending = (
            db.query(CityQuestionReply.city_question_reply_id)
            .filter_by(jurisdiction_id=jurisdiction_id, topic_slug=topic, question_key=key, status="pending")
            .first()
        )
        return (ask.last_asked_on.isoformat() if lately else None), pending is not None


def _record_ask(a: AskedIn) -> None:
    with _open_session() as db:
        pk = (a.jurisdiction_id, a.topic, a.question_key)
        for _ in range(2):  # two first asks can race to insert; the second then finds the row
            row = db.get(CityQuestionAsk, pk, with_for_update=True)
            if row is None:
                db.add(CityQuestionAsk(jurisdiction_id=pk[0], topic_slug=pk[1], question_key=pk[2], last_asked_on=_today(), ask_count=1))
            else:
                row.last_asked_on, row.ask_count = _today(), row.ask_count + 1
            try:
                db.commit()
                return
            except IntegrityError:
                db.rollback()


def _store_reply(r: ReplyIn) -> None:
    with _open_session() as db:
        waiting = (
            db.query(CityQuestionReply.city_question_reply_id)
            .filter(CityQuestionReply.jurisdiction_id == r.jurisdiction_id, CityQuestionReply.topic_slug == r.topic)
            .filter(CityQuestionReply.status.in_(("pending", "owner")))
            .count()
        )
        if waiting >= MAX_WAITING:
            raise HTTPException(status_code=409, detail="We already have replies for this place to check. Thank you.")
        db.add(
            CityQuestionReply(
                jurisdiction_id=r.jurisdiction_id, topic_slug=r.topic, question_key=r.question_key,
                reply_text=without_contact_details(r.reply_text), source_url=r.source_url, replied_on=r.replied_on,
            )
        )  # fmt: skip
        db.commit()


async def _known_place(jurisdiction_id: str) -> bool:
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        return bool(await conn.fetch("SELECT 1 FROM jurisdictions WHERE jurisdiction_id = $1", jurisdiction_id))


@router.get("", response_model=CityQuestionOut)
async def city_question(
    topic: str = Query(..., max_length=60),
    state: str = Query(..., min_length=2, max_length=40),
    city: str = Query(..., min_length=1, max_length=120),
) -> CityQuestionOut:
    """The question to send this city or town, and where. A topic or place with nothing to ask is ``available: false``."""
    if topic != RENTALS:
        return CityQuestionOut()
    code = _state_code(state)
    with tracer.start_as_current_span("city_question.get") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                p = one_place(await _rows(conn, _PLACE_SQL, code, city.strip()) or [])
                if p is None:
                    return CityQuestionOut()
                jid = p["jurisdiction_id"]
                caps = await _rows(conn, _CAPS_SQL, topic, jid)
                if caps is None:  # we can't tell what we already know about this place, so we don't ask
                    return CityQuestionOut()
                question = build_question(p["name"], caps)
                if question is None:
                    return CityQuestionOut(jurisdiction_id=jid, jurisdiction_name=p["name"])
                contact = pick_contact(await _rows(conn, _TOPIC_CONTACT_SQL, topic, jid), await _rows(conn, _OFFICE_SQL, jid), p["website_url"])
        except Exception as exc:
            span.record_exception(exc)
            logger.exception("city question failed")
            raise HTTPException(status_code=503, detail="The question is unavailable right now.") from exc
        try:
            asked, pending = await run_in_threadpool(_status, topic, jid, question.key)
        except Exception as exc:  # noqa: BLE001 - the question still works when the ask record can't be read
            span.record_exception(exc)
            logger.warning("could not read the ask record ({})", type(exc).__name__)
            asked, pending = None, False
        return CityQuestionOut(
            available=True, jurisdiction_id=jid, jurisdiction_name=p["name"], question=question, contact=contact,
            last_asked_on=asked, has_pending_reply=pending,
        )  # fmt: skip


async def _save(name: str, about: _About, fn: Any) -> None:
    with tracer.start_as_current_span(name) as span:
        span.set_attribute("jurisdiction_id", about.jurisdiction_id)
        try:
            known = await _known_place(about.jurisdiction_id)
            if known:
                await run_in_threadpool(fn, about)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            span.record_exception(exc)
            # Only the error's type: a database error can quote the reply's text.
            logger.error("{} failed ({})", name, type(exc).__name__)
            raise HTTPException(status_code=503, detail="This could not be saved right now.") from None
        if not known:
            raise HTTPException(status_code=404, detail="Unknown place.")


@router.post("/asked", status_code=204, response_class=Response)
async def question_asked(body: AskedIn) -> Response:
    """A reader opened the question in their email, phone or clipboard. We can't see whether they sent it."""
    await _save("city_question.asked", body, _record_ask)
    return Response(status_code=204)


@router.post("/replies", response_model=ReplyOut, status_code=201)
async def question_reply(body: ReplyIn) -> ReplyOut:
    """Keep a reader's reply for review. 201 only once it is stored, so the page can count it."""
    await _save("city_question.reply", body, _store_reply)
    return ReplyOut(stored=True)
