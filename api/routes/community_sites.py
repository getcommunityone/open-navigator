"""Free hosted community sites for places with no website of their own (#2754).

One plain page per eligible place, built only from records already in ``public``. Design, owner decision and the
eligibility rule: web_docs/docs/development/hosted-community-websites-design.md.

Eligibility (owner, 2026-12-16): a Census place (incorporated place or census-designated place), a county
subdivision that is a real government (town or township), or a county, with no ``website_url``. Never a special
district, a school district or a state. Read from ``public.jurisdictions``:

- ``jurisdiction_category`` in ('municipality', 'county'), or 'township' with ``is_government`` true;
- ``website_url`` is null;
- the Census FUNCSTAT is not I (inactive) or F (fictitious) (#3911).

Endpoints:

- ``GET /api/community-sites``: eligible places, filtered by ``state_code``, ordered by name.
- ``POST /api/community-sites/{id}/takedown``: hide the page at once (#3912); see the takedown section below.
- ``GET /api/community-sites/{id}``: one place's site. ``id`` is the jurisdiction_id or the Census geoid. 404 for an
  unknown place; an ineligible place answers 200 with ``eligible`` false and the reason, and no sections.

A community (``is_government`` false) shows the bodies and meetings of the town, township or county that governs it
(``governing_jurisdiction_id``, #2753), always labelled with that body's name; it never shows a meeting as its own.
Officials are public in their role and come from the roster marts only; no resident is returned. Empty lists mean we
hold nothing, never invented rows.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlparse

from core_lib.http.ratelimit import RateLimitConfig, RateLimiter, Rule, resolve_client_ip
from fastapi import APIRouter, HTTPException, Query, Request
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator

from api.routes.governing_bodies import (
    _BODIES_SQL,
    _MEMBERS_SQL,
    _SPEAKERS_SQL,
    Body,
    assemble_bodies,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/community-sites", tags=["community sites"])
tracer = trace.get_tracer(__name__)

# Raw Census types (jurisdictions.jurisdiction_category) a hosted site may be built for. Named, not excluded, so a
# special district added to the table later is still left out.
PLACE_CATEGORIES = frozenset({"municipality", "county"})
SUBDIVISION_CATEGORY = "township"

# Census FUNCSTAT codes for a place that no longer exists or never did as a community: I inactive, F fictitious
# (#3911). Such a place has no residents to serve, so it gets no hosted site.
INACTIVE_FUNCSTATS = frozenset({"I", "F"})

IneligibleReason = Literal[
    "not_a_census_place",
    "statistical_subdivision",
    "consolidated_city",
    "inactive_census_place",
    "has_website",
]

# The same rule as eligibility(), for SQL over public.jurisdictions (alias j).
ELIGIBLE_WHERE = """
    nullif(btrim(j.website_url), '') IS NULL
    AND j.governing_basis IS DISTINCT FROM 'consolidated_city'
    AND coalesce(j.funcstat, '') NOT IN ('I', 'F')
    AND (
        j.jurisdiction_category IN ('municipality', 'county')
        OR (j.jurisdiction_category = 'township' AND j.is_government)
    )
"""

RECENT_MEETINGS = 5


def eligibility(
    category: str | None,
    is_government: bool | None,
    website_url: str | None,
    governing_basis: str | None = None,
    funcstat: str | None = None,
) -> tuple[bool, IneligibleReason | None]:
    """Whether a place gets a hosted site, and why not when it doesn't.

    A merged city-county's county row (Davidson County) points at its city record (governing_basis
    'consolidated_city', #2777), which holds the government's website: it is not a place with no website.
    """
    if category == SUBDIVISION_CATEGORY:
        if not is_government:
            return False, "statistical_subdivision"
    elif category not in PLACE_CATEGORIES:
        return False, "not_a_census_place"
    if governing_basis == "consolidated_city":
        return False, "consolidated_city"
    if funcstat and funcstat.strip().upper() in INACTIVE_FUNCSTATS:
        return False, "inactive_census_place"
    if website_url and website_url.strip():
        return False, "has_website"
    return True, None


#: "From [government]" limits (#3912).
STATEMENT_DESCRIPTION_MAX = 400
STATEMENT_LABEL_MAX = 60
STATEMENT_LINKS_MAX = 5


class SitePlace(BaseModel):
    jurisdiction_id: str
    name: str
    display_name: str
    state_code: str
    state: str | None = None
    jurisdiction_type: str
    jurisdiction_category: str | None = None
    is_government: bool
    website_url: str | None = None


class GoverningLink(BaseModel):
    """Who governs the place: for a community its town, township or county; for a government, the place itself."""

    jurisdiction_id: str
    name: str
    state_code: str | None = None
    state: str | None = None
    website_url: str | None = None
    governing_basis: str | None = None


class SiteMeeting(BaseModel):
    meeting_body_id: str
    governing_body_id: str
    body_name: str
    meeting_title: str | None = None
    meeting_date: date | None = None
    video_url: str | None = None
    event_meeting_id: int | None = None


class SiteSource(BaseModel):
    section: str
    tables: list[str]
    updated_at: datetime | None = None


class StatementLink(BaseModel):
    """One of the government's own links: plain label, https address."""

    label: str = Field(..., min_length=1, max_length=STATEMENT_LABEL_MAX)
    url: str = Field(..., min_length=9, max_length=500)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("label is required")
        return v

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip()
        parsed = urlparse(v)
        if parsed.scheme != "https" or not parsed.netloc or "@" in parsed.netloc or " " in v:
            raise ValueError("url must be an https:// address")
        return v


class GovernmentStatement(BaseModel):
    """'From [government]' (#3912): the government's own short description and links, written under a verified
    claim and shown apart from the record, never over it."""

    government_name: str
    description: str | None = None
    links: list[StatementLink] = []
    updated_at: datetime | None = None


class CommunitySite(BaseModel):
    place: SitePlace
    kind: Literal["community", "government"]
    eligible: bool
    ineligible_reason: IneligibleReason | None = None
    # Null for a community whose governing body we don't know yet (Alaska's unorganized borough, for one).
    governing: GoverningLink | None = None
    bodies: list[Body]
    recent_meetings: list[SiteMeeting]
    sources: list[SiteSource]
    # #3912: the government's own words, "From [government]"; null unless a verified claimant wrote them.
    from_government: GovernmentStatement | None = None


class SiteListItem(BaseModel):
    jurisdiction_id: str
    display_name: str
    state_code: str
    state: str | None = None
    jurisdiction_type: str
    kind: Literal["community", "government"]
    governing_jurisdiction_id: str | None = None
    governing_name: str | None = None


class SiteList(BaseModel):
    state_code: str | None = None
    total: int
    limit: int
    offset: int
    places: list[SiteListItem]


_PLACE_SQL = """
    SELECT j.jurisdiction_id, j.name, j.display_name, j.state_code, j.state_name, j.jurisdiction_type,
           j.jurisdiction_category, j.is_government, j.website_url, j.governing_jurisdiction_id, j.governing_basis,
           j.funcstat, j.published_at,
           coalesce(nullif(btrim(g.display_name), ''), g.name) AS governing_name,
           g.state_code AS governing_state_code, g.state_name AS governing_state_name,
           g.website_url AS governing_website_url
    FROM public.jurisdictions j
    LEFT JOIN public.jurisdictions g ON g.jurisdiction_id = j.governing_jurisdiction_id
    WHERE j.jurisdiction_id = $1 OR j.geoid = $1
    ORDER BY (j.jurisdiction_id = $1) DESC, j.jurisdiction_type
    LIMIT 1
"""

# #2943: the row's own recording wins; a YouTube link is built only for a YouTube-shaped id.
_RECENT_MEETINGS_SQL = """
    SELECT mb.meeting_body_id, mb.governing_body_id, g.body_name, mb.meeting_title, mb.meeting_date,
           COALESCE(mb.video_url, CASE WHEN mb.video_id ~ '^[A-Za-z0-9_-]+$'
                                       THEN 'https://www.youtube.com/watch?v=' || mb.video_id END) AS video_url,
           mb.event_meeting_id
    FROM public.meeting_body mb
    JOIN public.governing_body g ON g.governing_body_id = mb.governing_body_id
    WHERE g.jurisdiction_id = $1
    ORDER BY mb.meeting_date DESC NULLS LAST, mb.meeting_body_id
    LIMIT $2
"""

_LIST_SQL = f"""
    SELECT j.jurisdiction_id, j.display_name, j.state_code, j.state_name, j.jurisdiction_type, j.is_government,
           j.governing_jurisdiction_id,
           coalesce(nullif(btrim(g.display_name), ''), g.name) AS governing_name,
           count(*) OVER () AS total
    FROM public.jurisdictions j
    LEFT JOIN public.jurisdictions g ON g.jurisdiction_id = j.governing_jurisdiction_id
    WHERE {ELIGIBLE_WHERE}
      AND ($1::text IS NULL OR j.state_code = $1)
      AND NOT EXISTS (
          SELECT 1 FROM public.community_site_takedown t
          WHERE t.jurisdiction_id = j.jurisdiction_id AND t.status = 'hidden'
      )
    ORDER BY j.display_name, j.jurisdiction_id
    LIMIT $2 OFFSET $3
"""


# --- Takedown (#3912) ------------------------------------------------------------------------------------------------
# A request hides the page at once; an admin restores it (admin UI lives in agile-navigator). Data minimisation: we
# store the jurisdiction, a short reason and the time. No name, email or contact is collected, and the reason is never
# logged. The table is app-owned and created on first use, the same pattern as public.donation_action.
TAKEDOWN_TABLE = "public.community_site_takedown"
TAKEDOWN_CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TAKEDOWN_TABLE} (
    takedown_id     bigserial PRIMARY KEY,
    jurisdiction_id text NOT NULL,  -- checked against public.jurisdictions in the route: it is a view (no FK target)
    reason          text NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 500),
    status          text NOT NULL DEFAULT 'hidden' CHECK (status IN ('hidden', 'restored')),
    requested_at    timestamptz NOT NULL DEFAULT now(),
    restored_at     timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS community_site_takedown_one_hidden
    ON {TAKEDOWN_TABLE} (jurisdiction_id) WHERE status = 'hidden'
"""
_TAKEDOWN_INSERT_SQL = f"""
INSERT INTO {TAKEDOWN_TABLE} (jurisdiction_id, reason) VALUES ($1, $2)
ON CONFLICT (jurisdiction_id) WHERE status = 'hidden' DO NOTHING
RETURNING takedown_id, requested_at
"""
_TAKEDOWN_HIDDEN_SQL = (
    f"SELECT 1 FROM {TAKEDOWN_TABLE} WHERE jurisdiction_id = $1 AND status = 'hidden' LIMIT 1"
)
_RESOLVE_SQL = """
    SELECT j.jurisdiction_id FROM public.jurisdictions j
    WHERE j.jurisdiction_id = $1 OR j.geoid = $1
    ORDER BY (j.jurisdiction_id = $1) DESC, j.jurisdiction_type
    LIMIT 1
"""
_takedown_table_ready = False

# A takedown hides a page at once with no sign-in, so a script must not be able to hide every page. One person sends
# one or two requests: each address gets a few an hour, and all addresses together a fixed number, per API process.
_TAKEDOWN_PER_PERSON = Rule.parse("community-takedown-person", "5/hour burst 3")
_TAKEDOWN_EVERYONE = Rule.parse("community-takedown-everyone", "20/hour burst 20")
_takedown_limiter = RateLimiter(RateLimitConfig())


def _check_takedown_limit(request: Request) -> None:
    """429 over either limit, with where to write instead, so a real request is never a dead end."""
    ip = getattr(request.state, "client_ip", None) or resolve_client_ip(
        request.scope, _takedown_limiter.config.trusted_proxies
    )
    allowed, _, wait = _takedown_limiter.hit(ip, _TAKEDOWN_PER_PERSON)
    if allowed:
        allowed, _, wait = _takedown_limiter.hit("all", _TAKEDOWN_EVERYONE)
        if not allowed:
            logger.warning("community site takedowns are over the hourly limit for everyone")
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many takedown requests. Try again later, or write to us on the contact page.",
            headers={"Retry-After": str(int(wait) + 1)},
        )


# The statement shows only while the claim it was written under is still verified (rejecting the claim hides it).
# The table is app-owned (api/models.py, created at start-up); before it exists the page simply has no statement.
_STATEMENT_SQL = """
    SELECT s.description, s.links::text AS links, s.updated_at
    FROM community_site_statement s
    JOIN community_site_claim c ON c.community_site_claim_id = s.community_site_claim_id
    WHERE s.jurisdiction_id = $1 AND c.status = 'verified'
"""


def statement_from_row(row: dict[str, Any] | None, government_name: str) -> GovernmentStatement | None:
    """The GovernmentStatement for a stored row, or None when there is nothing to show."""
    if not row:
        return None
    raw = row.get("links")
    try:
        items = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except ValueError:
        items = []
    links: list[StatementLink] = []
    for item in items if isinstance(items, list) else []:
        try:
            links.append(StatementLink(**item))
        except (TypeError, ValueError):
            continue  # a link that no longer validates is left out, never shown half-formed
    description = (row.get("description") or "").strip() or None
    if not description and not links:
        return None
    return GovernmentStatement(
        government_name=government_name,
        description=description,
        links=links[:STATEMENT_LINKS_MAX],
        updated_at=row.get("updated_at"),
    )


async def _government_statement(conn: Any, jurisdiction_id: str, government_name: str) -> GovernmentStatement | None:
    try:
        row = await conn.fetchrow(_STATEMENT_SQL, jurisdiction_id)
    except Exception as exc:  # noqa: BLE001 - table not created yet, or an older serving copy: no statement
        logger.warning("community site statement unavailable for {}: {}", jurisdiction_id, exc)
        return None
    return statement_from_row(dict(row) if row else None, government_name)


async def _ensure_takedown_table(conn: Any) -> None:
    """Create the takedown table once per process (idempotent DDL)."""
    global _takedown_table_ready
    if not _takedown_table_ready:
        await conn.execute(TAKEDOWN_CREATE_SQL)
        _takedown_table_ready = True


class TakedownIn(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("reason is required")
        return v


class TakedownOut(BaseModel):
    jurisdiction_id: str
    hidden: bool
    already_hidden: bool
    requested_at: datetime | None = None


def hidden_page_error() -> HTTPException:
    """410 Gone with no page content: only the flag the UI needs to show 'this page was taken down'."""
    return HTTPException(
        status_code=410,
        detail={"hidden": True, "message": "This community page was taken down at a request."},
    )


def governing_link(row: dict[str, Any]) -> GoverningLink | None:
    """A government links itself; a community links the body that governs it, or nothing when we don't know it."""
    if row["is_government"]:
        return GoverningLink(
            jurisdiction_id=row["jurisdiction_id"],
            name=row.get("display_name") or row["name"],
            state_code=row.get("state_code"),
            state=row.get("state_name"),
            website_url=row.get("website_url"),
        )
    if not row.get("governing_jurisdiction_id") or not row.get("governing_name"):
        return None
    return GoverningLink(
        jurisdiction_id=row["governing_jurisdiction_id"],
        name=row["governing_name"],
        state_code=row.get("governing_state_code"),
        state=row.get("governing_state_name"),
        website_url=row.get("governing_website_url"),
        governing_basis=row.get("governing_basis"),
    )


def sources(published_at: datetime | None) -> list[SiteSource]:
    return [
        SiteSource(
            section="Place and who governs it",
            tables=["public.jurisdictions"],
            updated_at=published_at,
        ),
        SiteSource(
            section="Who represents you",
            tables=["public.governing_body", "public.body_membership"],
        ),
        SiteSource(section="Recent meetings", tables=["public.meeting_body"]),
    ]


@router.get("", response_model=SiteList)
async def list_community_sites(
    state_code: str | None = Query(
        None, min_length=2, max_length=2, description="2-letter state code"
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> SiteList:
    """Places eligible for a hosted site (the #2754 rule), by name."""
    sc = state_code.upper() if state_code else None
    with tracer.start_as_current_span("list_community_sites") as span:
        span.set_attribute("state_code", sc or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                await _ensure_takedown_table(conn)
                rows = [dict(r) for r in await conn.fetch(_LIST_SQL, sc, limit, offset)]
        except Exception as exc:  # noqa: BLE001 - surface as 500 without internals
            logger.error("community site list failed for {}: {}", sc, exc)
            raise HTTPException(
                status_code=500, detail="Failed to load community sites"
            )
        span.set_attribute("row_count", len(rows))
        return SiteList(
            state_code=sc,
            total=int(rows[0]["total"]) if rows else 0,
            limit=limit,
            offset=offset,
            places=[
                SiteListItem(
                    jurisdiction_id=r["jurisdiction_id"],
                    display_name=r["display_name"],
                    state_code=r["state_code"],
                    state=r.get("state_name"),
                    jurisdiction_type=r["jurisdiction_type"],
                    kind="government" if r["is_government"] else "community",
                    governing_jurisdiction_id=r.get("governing_jurisdiction_id"),
                    governing_name=r.get("governing_name"),
                )
                for r in rows
            ],
        )


@router.get("/{jurisdiction_id}", response_model=CommunitySite)
async def get_community_site(jurisdiction_id: str) -> CommunitySite:
    """One place's hosted site: the not-official banner's governing body, who represents it, and recent meetings."""
    with tracer.start_as_current_span("get_community_site") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        bodies: list[dict[str, Any]] = []
        members: list[dict[str, Any]] = []
        speakers: list[dict[str, Any]] = []
        meetings: list[dict[str, Any]] = []
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                found = await conn.fetchrow(_PLACE_SQL, jurisdiction_id)
                if found is None:
                    raise HTTPException(status_code=404, detail="Unknown jurisdiction")
                row = dict(found)
                await _ensure_takedown_table(conn)
                if await conn.fetchrow(_TAKEDOWN_HIDDEN_SQL, row["jurisdiction_id"]):
                    raise hidden_page_error()
                eligible, reason = eligibility(
                    row.get("jurisdiction_category"),
                    row["is_government"],
                    row.get("website_url"),
                    row.get("governing_basis"),
                    row.get("funcstat"),
                )
                gov = governing_link(row)
                statement = (
                    await _government_statement(
                        conn, row["jurisdiction_id"], row.get("display_name") or row["name"]
                    )
                    if eligible and row["is_government"]
                    else None
                )
                if eligible and gov is not None:
                    bodies = [
                        dict(r)
                        for r in await conn.fetch(_BODIES_SQL, gov.jurisdiction_id)
                    ]
                    ids = [b["governing_body_id"] for b in bodies]
                    if ids:
                        members = [dict(r) for r in await conn.fetch(_MEMBERS_SQL, ids)]
                        speakers = [
                            dict(r) for r in await conn.fetch(_SPEAKERS_SQL, ids)
                        ]
                        meetings = [
                            dict(r)
                            for r in await conn.fetch(
                                _RECENT_MEETINGS_SQL,
                                gov.jurisdiction_id,
                                RECENT_MEETINGS,
                            )
                        ]
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - surface as 500 without internals
            logger.error("community site query failed for {}: {}", jurisdiction_id, exc)
            raise HTTPException(
                status_code=500, detail="Failed to load the community site"
            )
        span.set_attribute("eligible", eligible)
        span.set_attribute("body_count", len(bodies))
        return CommunitySite(
            place=SitePlace(
                jurisdiction_id=row["jurisdiction_id"],
                name=row["name"],
                display_name=row.get("display_name") or row["name"],
                state_code=row["state_code"],
                state=row.get("state_name"),
                jurisdiction_type=row["jurisdiction_type"],
                jurisdiction_category=row.get("jurisdiction_category"),
                is_government=row["is_government"],
                website_url=row.get("website_url"),
            ),
            kind="government" if row["is_government"] else "community",
            eligible=eligible,
            ineligible_reason=reason,
            governing=gov,
            bodies=assemble_bodies(bodies, members, speakers),
            recent_meetings=[SiteMeeting(**m) for m in meetings],
            sources=sources(row.get("published_at")),
            from_government=statement,
        )


@router.post("/{jurisdiction_id}/takedown", response_model=TakedownOut)
async def request_takedown(jurisdiction_id: str, body: TakedownIn, request: Request) -> TakedownOut:
    """Hide a place's community page at once. Repeating the request changes nothing (``already_hidden`` true).

    ``jurisdiction_id`` is the jurisdiction_id or the Census geoid. 404 for an unknown place. Only the reason is
    stored, and it is never logged. 429 over the takedown limits.
    """
    _check_takedown_limit(request)
    with tracer.start_as_current_span("community_site_takedown") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                found = await conn.fetchrow(_RESOLVE_SQL, jurisdiction_id)
                if found is None:
                    raise HTTPException(status_code=404, detail="Unknown jurisdiction")
                jid = found["jurisdiction_id"]
                await _ensure_takedown_table(conn)
                inserted = await conn.fetchrow(_TAKEDOWN_INSERT_SQL, jid, body.reason)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - surface as 500 without internals
            logger.error("community site takedown failed for {}: {}", jurisdiction_id, type(exc).__name__)
            raise HTTPException(status_code=500, detail="Failed to record the takedown request")
        logger.info("community site hidden by takedown request: {}", jid)
        return TakedownOut(
            jurisdiction_id=jid,
            hidden=True,
            already_hidden=inserted is None,
            requested_at=inserted["requested_at"] if inserted else None,
        )
