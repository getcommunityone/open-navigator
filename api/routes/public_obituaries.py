"""The free public obituary API and RSS feed (#3242): published notices only, no key, open CORS.

Routes:

* ``GET /api/v1/public/obituaries`` with ``page`` (from 1), ``limit`` (1 to 100, default 20), ``q`` (full-text search
  on the name and the text), ``city``, ``state_code`` and ``since_date`` (a death date on or after it). Newest
  ``published_at`` first. Answers ``{items, page, limit, total}``. With ``q``, each item also carries
  ``match_snippet``: a verbatim passage of the notice with the matched words in ``<mark>`` (Postgres ``ts_headline``),
  as ``api/CLAUDE.md`` asks of every filtered result.
* ``GET /api/v1/public/obituaries/{id_or_slug}``: one notice. A notice that isn't published (pending review,
  archived, removed) is 404, the same as one that doesn't exist.
* ``GET /obituaries/feed.xml``: RSS 2.0, the latest 50 published notices, with an ``atom:link rel="self"``.

A notice is served only when ``status = 'published'``, ``published_at`` is set and ``removed_at`` is not. The private
columns (``submitted_text``, ``submitter_email``, ``privacy_flags``) and the review columns are never read into an
answer: each item is built field by field from ``PublicObituary``. Every item carries its licence
(``license_type``, ``license_url``, ``attribution``).

Open CORS (``Access-Control-Allow-Origin: *``, no credentials) is added for these paths only, by
``api.public_cors.PublicCORSMiddleware``; the rate limit is 100 requests a minute per IP (``api/main.py``,
``RateLimitConfig``), answering 429 with ``Retry-After``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from email.utils import format_datetime
from typing import Any, Literal
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Obituary, ObituaryPartner
from api.seo import site_url

router = APIRouter(prefix="/v1/public", tags=["obituaries (public)"])
feed_router = APIRouter(tags=["obituaries (public)"])
tracer = trace.get_tracer(__name__)

PUBLIC_PREFIXES = ("/api/v1/public", "/obituaries/feed.xml")
MAX_LIMIT = 100
FEED_SIZE = 50
CACHE_CONTROL = "public, max-age=300"

LICENSES: dict[str, tuple[str, str]] = {
    # license_type: (label used in the attribution line, licence URL)
    "CC-BY-4.0": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "CC0": ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
}
SERVICE_KEYS = ("date", "time", "location_name", "address", "livestream_url")


class PartnerSource(BaseModel):
    type: Literal["partner"] = "partner"
    name: str
    website_url: str | None = None


class FamilySource(BaseModel):
    type: Literal["family"] = "family"


class PublicObituary(BaseModel):
    id: str
    slug: str
    url: str
    full_name: str
    birth_date: date | None = None
    death_date: date
    age: int | None = None
    city: str | None = None
    region: str | None = None
    state_code: str | None = None
    state: str | None = None
    obituary_text: str
    photo_url: str | None = None
    service_details: dict[str, Any] | None = None
    source: PartnerSource | FamilySource
    license_type: str
    license_url: str
    attribution: str
    published_at: datetime
    updated_at: datetime
    match_snippet: str | None = None


class PublicObituaryList(BaseModel):
    items: list[PublicObituary]
    page: int
    limit: int
    total: int


def notice_url(slug: str) -> str:
    return f"{site_url()}/obituaries/{slug}"


def _service(details: Any) -> dict[str, Any] | None:
    if not isinstance(details, dict):
        return None
    kept = {k: details[k] for k in SERVICE_KEYS if details.get(k) not in (None, "")}
    return kept or None


def _attribution(full_name: str, partner_name: str | None, license_type: str) -> str:
    label = LICENSES.get(license_type, (license_type, ""))[0]
    via = (
        f"from {partner_name} via CommunityOne" if partner_name else "via CommunityOne"
    )
    return f"Obituary of {full_name}, {via}, {label}"


def to_public(
    row: Obituary, partner: ObituaryPartner | None, snippet: str | None = None
) -> PublicObituary:
    """Build the served object field by field: nothing private can ride along."""
    source: PartnerSource | FamilySource = (
        PartnerSource(name=partner.name, website_url=partner.website_url)
        if partner is not None
        else FamilySource()
    )
    return PublicObituary(
        id=str(row.id),
        slug=row.slug,
        url=notice_url(row.slug),
        full_name=row.full_name,
        birth_date=row.birth_date,
        death_date=row.death_date,
        age=row.age,
        city=row.city,
        region=row.region,
        state_code=row.state_code,
        state=row.state,
        obituary_text=row.obituary_text,
        photo_url=row.photo_url,
        service_details=_service(row.service_details),
        source=source,
        license_type=row.license_type,
        license_url=LICENSES.get(row.license_type, ("", ""))[1],
        attribution=_attribution(
            row.full_name,
            partner.name if partner is not None else None,
            row.license_type,
        ),
        published_at=row.published_at,
        updated_at=row.updated_at,
        match_snippet=snippet,
    )


def _published():
    return (
        Obituary.status == "published",
        Obituary.published_at.is_not(None),
        Obituary.removed_at.is_(None),
    )


def _is_postgres(db: Session) -> bool:
    return db.get_bind().dialect.name == "postgresql"


def _search_clause(db: Session, q: str):
    if _is_postgres(db):
        doc = func.to_tsvector(
            "english", func.concat_ws(" ", Obituary.full_name, Obituary.obituary_text)
        )
        return doc.op("@@")(func.websearch_to_tsquery("english", q)), func.ts_headline(
            "english",
            Obituary.obituary_text,
            func.websearch_to_tsquery("english", q),
            "StartSel=<mark>, StopSel=</mark>, MaxFragments=1, MaxWords=30, MinWords=10",
        )
    # SQLite (tests): every word must appear in the name or the text.
    words = [w for w in q.split() if w]
    clauses = [
        or_(Obituary.full_name.ilike(f"%{w}%"), Obituary.obituary_text.ilike(f"%{w}%"))
        for w in words
    ]
    return (and_(*clauses) if clauses else None), None


def _plain_snippet(text: str, q: str, width: int = 120) -> str | None:
    """A verbatim passage around the first matched word, with each matched word in <mark> (SQLite only)."""
    lower = text.lower()
    hits = [(lower.find(w.lower()), w) for w in q.split() if lower.find(w.lower()) >= 0]
    if not hits:
        return None
    start = max(min(i for i, _ in hits) - width // 2, 0)
    passage = text[start : start + width]
    for _, w in hits:
        idx = passage.lower().find(w.lower())
        if idx >= 0:
            passage = f"{passage[:idx]}<mark>{passage[idx : idx + len(w)]}</mark>{passage[idx + len(w) :]}"
    return passage


@router.get("/obituaries", response_model=PublicObituaryList)
async def list_obituaries(
    response: Response,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=MAX_LIMIT),
    q: str | None = Query(None, max_length=200),
    city: str | None = Query(None, max_length=100),
    state_code: str | None = Query(None, min_length=2, max_length=2),
    since_date: date | None = None,
    db: Session = Depends(get_db),
):
    """Published notices, newest first, filtered by text, place and death date."""
    response.headers["Cache-Control"] = CACHE_CONTROL
    q = (q or "").strip() or None
    with tracer.start_as_current_span("public-obituaries.list") as span:
        span.set_attribute("obituaries.page", page)
        span.set_attribute("obituaries.limit", limit)
        span.set_attribute("obituaries.has_q", q is not None)
        filters = list(_published())
        if city:
            filters.append(func.lower(Obituary.city) == city.strip().lower())
        if state_code:
            filters.append(Obituary.state_code == state_code.upper())
        if since_date:
            filters.append(Obituary.death_date >= since_date)
        headline = None
        if q:
            clause, headline = _search_clause(db, q)
            if clause is not None:
                filters.append(clause)
        total = db.execute(
            select(func.count()).select_from(Obituary).where(*filters)
        ).scalar_one()
        columns = [Obituary, ObituaryPartner] + (
            [headline.label("snippet")] if headline is not None else []
        )
        rows = db.execute(
            select(*columns)
            .outerjoin(
                ObituaryPartner,
                ObituaryPartner.partner_id == Obituary.source_partner_id,
            )
            .where(*filters)
            .order_by(Obituary.published_at.desc(), Obituary.id)
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
        items = []
        for r in rows:
            snippet = None
            if q:
                snippet = (
                    r[2]
                    if headline is not None
                    else _plain_snippet(r[0].obituary_text, q)
                )
            items.append(to_public(r[0], r[1], snippet))
        span.set_attribute("obituaries.returned", len(items))
    return PublicObituaryList(items=items, page=page, limit=limit, total=total)


def _parse_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


@router.get("/obituaries/{id_or_slug}", response_model=PublicObituary)
async def get_obituary(
    id_or_slug: str, response: Response, db: Session = Depends(get_db)
):
    """One published notice by id or slug; anything not published is 404."""
    response.headers["Cache-Control"] = CACHE_CONTROL
    as_id = _parse_uuid(id_or_slug)
    key = Obituary.id == as_id if as_id is not None else Obituary.slug == id_or_slug
    row = db.execute(
        select(Obituary, ObituaryPartner)
        .outerjoin(
            ObituaryPartner, ObituaryPartner.partner_id == Obituary.source_partner_id
        )
        .where(key, *_published())
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Obituary not found")
    return to_public(row[0], row[1])


def build_feed(items: list[PublicObituary], built_at: datetime) -> str:
    base = site_url()
    self_url = f"{base}/obituaries/feed.xml"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        "<title>CommunityOne obituaries</title>",
        f"<link>{escape(base)}/obituaries</link>",
        (
            "<description>Obituary notices published on CommunityOne, free to reuse under each notice's licence.</description>"
        ),
        "<language>en-us</language>",
        f"<lastBuildDate>{format_datetime(built_at)}</lastBuildDate>",
        f'<atom:link href="{escape(self_url)}" rel="self" type="application/rss+xml"/>',
    ]
    for item in items:
        place = ", ".join(p for p in (item.city, item.state_code) if p)
        title = f"{item.full_name} ({place})" if place else item.full_name
        parts += [
            "<item>",
            f"<title>{escape(title)}</title>",
            f"<link>{escape(item.url)}</link>",
            f'<guid isPermaLink="true">{escape(item.url)}</guid>',
            f"<pubDate>{format_datetime(item.published_at)}</pubDate>",
            f"<description>{escape(item.obituary_text)}\n\n{escape(item.attribution)}</description>",
            "</item>",
        ]
    parts += ["</channel>", "</rss>"]
    return "\n".join(parts) + "\n"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@feed_router.get("/obituaries/feed.xml", include_in_schema=False)
async def obituaries_feed(db: Session = Depends(get_db)):
    """RSS 2.0: the latest 50 published notices."""
    rows = db.execute(
        select(Obituary, ObituaryPartner)
        .outerjoin(
            ObituaryPartner, ObituaryPartner.partner_id == Obituary.source_partner_id
        )
        .where(*_published())
        .order_by(Obituary.published_at.desc(), Obituary.id)
        .limit(FEED_SIZE)
    ).all()
    items = [to_public(r[0], r[1]) for r in rows]
    for item in items:
        item.published_at = _aware(item.published_at)
    built = max((i.published_at for i in items), default=datetime.now(UTC))
    logger.debug("obituary feed: {} items", len(items))
    return Response(
        content=build_feed(items, built),
        media_type="application/rss+xml; charset=utf-8",
        headers={"Cache-Control": CACHE_CONTROL},
    )
