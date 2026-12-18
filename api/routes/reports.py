"""Reader reports (#4284): "Report a mistake" on a summary, transcript, decision, page or chat answer.

``POST /api/reports``   keeps the report for review; nothing here serves one

No sign-in, and nothing about who sent it is kept. Email addresses and phone numbers are taken out of everything a reader
typed before it is stored, and no report text is logged. The same report sent again while it waits adds to its count
instead of a new row. Design: ``web_docs/docs/development/reader-reports.md``.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit

from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from api.models import ErrorReport
from api.routes.city_questions import without_contact_details

router = APIRouter(prefix="/api/reports", tags=["reports"])
tracer = trace.get_tracer(__name__)

RecordType = Literal["meeting_summary", "transcript", "decision", "meeting", "chat_answer", "page"]
Kind = Literal[
    "wrong_fact", "wrong_place", "wrong_person", "wrong_date", "out_of_date", "missing", "not_in_sources", "privacy", "other"
]

#: Scope a page keeps in its address. Anything else in the query (a typed address, a search, a token) is dropped.
SCOPE_KEYS = frozenset({"state", "city", "county", "scope", "screen"})
#: New reports a day, all readers together. High enough that one address, at 3 a minute, needs most of a day to fill it.
MAX_PER_DAY = 3000
MAX_LINKS = 2
_LINK = re.compile(r"https?://|www\.", re.IGNORECASE)


def _clean(v: str | None) -> str | None:
    v = without_contact_details((v or "").replace("\x00", "")).strip()
    return v or None


class ChatSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., max_length=300)
    url: str = Field("", max_length=500)

    @field_validator("url")
    @classmethod
    def _link(cls, v: str) -> str:
        if v and not re.match(r"(https?://|/)[^\s<>\"]*$", v):
            raise ValueError("a source link starts with / or https://")
        return v


class ChatAnswer(BaseModel):
    """What the chat said, kept with the report: the answer is kept nowhere else."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=4000)
    answer: str = Field(..., min_length=1, max_length=10000)
    sources: list[ChatSource] = Field(default_factory=list, max_length=20)
    model: str | None = Field(None, max_length=80)
    prompt_version: str | None = Field(None, max_length=40)


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_type: RecordType
    record_id: str | None = Field(None, pattern=r"^[A-Za-z0-9:_.-]{1,80}$")
    kind: Kind
    page_path: str = Field(..., min_length=1, max_length=1000)
    state_code: str | None = Field(None, pattern=r"^[A-Z]{2}$")
    place: str | None = Field(None, max_length=120)
    note: str | None = Field(None, max_length=2000)
    chat: ChatAnswer | None = None

    @field_validator("page_path")
    @classmethod
    def _page_and_scope(cls, v: str) -> str:
        if not v.startswith("/") or v.startswith("//"):
            raise ValueError("page_path is a path on this site")
        u = urlsplit(v)
        query = urlencode([(k, _clean(x) or "") for k, x in parse_qsl(u.query) if k in SCOPE_KEYS and len(x) <= 80])
        return without_contact_details(u.path) + (f"?{query}" if query else "")

    @field_validator("note")
    @classmethod
    def _note(cls, v: str | None) -> str | None:
        if v and len(_LINK.findall(v)) > MAX_LINKS:
            raise ValueError(f"a note can hold at most {MAX_LINKS} links")
        return _clean(v)

    @field_validator("place")
    @classmethod
    def _place(cls, v: str | None) -> str | None:
        return _clean(v)

    @model_validator(mode="after")
    def _right_record(self) -> ReportIn:
        if (self.record_type == "chat_answer") != (self.chat is not None):
            raise ValueError("a chat answer is reported with its question and answer, and nothing else is")
        if self.record_type not in ("chat_answer", "page") and not self.record_id:
            raise ValueError("say which record the report is about")
        if self.kind == "other" and not self.note:
            raise ValueError("say what is wrong")
        return self


class ReportOut(BaseModel):
    stored: bool


def _open_session() -> Session:
    """A session on the API's own database (patched in tests)."""
    from api.database import SessionLocal

    return SessionLocal()


def _store(r: ReportIn) -> bool:
    """Keep the report. False when the day is full."""
    now = datetime.now(UTC)
    question = _clean(r.chat.question) if r.chat else None
    answer = (_clean(r.chat.answer) or "") if r.chat else None
    with _open_session() as db:
        same = (
            db.query(ErrorReport)
            .filter_by(status="new", record_type=r.record_type, kind=r.kind, page_path=r.page_path)
            .filter(
                ErrorReport.record_id.is_not_distinct_from(r.record_id),
                ErrorReport.note.is_not_distinct_from(r.note),
                ErrorReport.chat_question.is_not_distinct_from(question),
                ErrorReport.chat_answer.is_not_distinct_from(answer),
            )
            .with_for_update()
            .first()
        )
        if same is not None:
            same.report_count += 1
            same.last_reported_at = now
            db.commit()
            return True
        if db.query(ErrorReport).filter(ErrorReport.created_at > now - timedelta(days=1)).count() >= MAX_PER_DAY:
            return False
        db.add(
            ErrorReport(
                record_type=r.record_type,
                record_id=r.record_id,
                kind=r.kind,
                page_path=r.page_path,
                state_code=r.state_code,
                place=r.place,
                note=r.note,
                chat_question=question,
                chat_answer=answer,
                chat_sources=[s.model_dump() for s in r.chat.sources] if r.chat else None,
                chat_model=r.chat.model if r.chat else None,
                chat_prompt_version=r.chat.prompt_version if r.chat else None,
            )
        )
        db.commit()
        return True


@router.post("", response_model=ReportOut, status_code=201)
async def report_mistake(body: ReportIn) -> ReportOut:
    """Keep a reader's report. 201 only once it is stored, so the page can say so."""
    with tracer.start_as_current_span("reports.create") as span:
        span.set_attribute("report.record_type", body.record_type)
        span.set_attribute("report.kind", body.kind)
        try:
            stored = await run_in_threadpool(_store, body)
        except Exception as exc:  # noqa: BLE001
            # Only the error's type, in the span and the log: a database error can quote the report's text.
            span.set_attribute("error.type", type(exc).__name__)
            logger.error("a reader report could not be saved ({})", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Your report could not be saved right now.") from None
        if not stored:
            logger.warning("reader reports: the daily limit of {} is reached", MAX_PER_DAY)
            raise HTTPException(status_code=429, detail="We have more reports than we can take today.")
        logger.info("reader report saved: record_type={} kind={}", body.record_type, body.kind)
        return ReportOut(stored=True)
