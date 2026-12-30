"""Who governs a place: its bodies, their members and roles, and officials heard recently (#1445).

Reads the public serving copies of the dbt marts built for #1441:

- ``public.governing_body``: one row per jurisdiction x body (council, county commission, planning and zoning,
  board of adjustment, committees...), with meeting counts and date range.
- ``public.body_membership``: members and roles (officials data, council roster, Legistar, OpenStates).
- ``public.body_recent_speaker``: roster members heard in the body's recent meetings (chair calls, roll calls),
  with a link to the moment.
- ``public.meeting_body``: the meetings each body held.

Endpoints:

- ``GET /api/jurisdictions/{id}/bodies``: id is the jurisdiction_id ('tuscaloosa_0177256') or the Census geoid
  ('0177256', what the place pages link with). 404 for an unknown place; an empty ``bodies`` list (not invented
  bodies) when we know none.
- ``GET /api/bodies/{id}``: the body, its members, recent speakers and recent meetings.

Members: current seats, plus seats that ended in the last year (``is_current`` false, with ``end_date``) so a vacancy
reads as a vacancy. Officials are public in their role; no resident is ever returned (the marts hold roster members
only). Design: web_docs/docs/development/governing-bodies.md
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any, Optional

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["governing bodies"])
tracer = trace.get_tracer(__name__)

ROLE_ORDER = {
    "mayor": 0, "president": 1, "president_pro_tem": 2, "vice_mayor": 3, "chair": 4, "vice_chair": 5,
    "council_member": 6, "alderman": 6, "commissioner": 6, "supervisor": 6, "legislator": 6, "member": 7,
    "clerk": 8, "staff": 9,
}


_UNSETTLED = (
    "Names our records give as the current mayor when they give more than one and no date says who holds the office now "
    "(#5595). They are left out of ``members`` and ``member_count``."
)


class BodyMember(BaseModel):
    body_membership_id: str
    person_id: Optional[str] = None
    member_name: str
    role: str
    role_title: Optional[str] = None
    district: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: bool
    source: str
    photo_url: Optional[str] = Field(None, description="The official's photo on their government's own site, when we hold one (#4398).")
    biography: Optional[str] = Field(None, description="The start of the official's published biography (600 characters), when we hold one.")
    biography_names_family: bool = Field(
        False,
        description="The biography mentions the official's family. Shown as the official published it (owner, #4403); flagged for review.",
    )
    meetings_read: Optional[int] = Field(
        None,
        description="Distinct meetings of this body with a passed speaker-turn reading (#4677); null when unavailable.",
    )
    meetings_spoke: Optional[int] = Field(
        None,
        description="Read meetings of this body in which a rules-matched official turn belonged to this member (#4677).",
    )


class RecentSpeaker(BaseModel):
    person_id: Optional[str] = None
    member_name: str
    role: Optional[str] = None
    meetings_heard: int
    last_heard_date: Optional[date] = None
    moment_url: Optional[str] = None
    attribution_method: Optional[str] = None


class Body(BaseModel):
    governing_body_id: str
    body_name: str
    body_type: str
    is_primary: bool
    # #2536: where body_name comes from: observed (its meetings), source (a named source) or default (the usual name for
    # its state and type, not confirmed for this place). Null on a served copy built before #2536.
    name_source: Optional[str] = None
    meeting_count: int
    first_meeting_date: Optional[date] = None
    last_meeting_date: Optional[date] = None
    member_count: int
    unsettled_mayors: list[str] = Field(default_factory=list, description=_UNSETTLED)
    members: list[BodyMember]
    recent_speakers: list[RecentSpeaker]


class JurisdictionBodies(BaseModel):
    jurisdiction_id: str
    jurisdiction_name: str
    state_code: Optional[str] = None
    state: Optional[str] = None
    # #2762: for a place with no government of its own (a Census community such as Arlington, VA), the town,
    # township or county that governs it (jurisdictions.governing_jurisdiction_id, #2753). Null for a government.
    governing_jurisdiction_id: Optional[str] = None
    # How it was chosen: town_or_township, county or consolidated_city (#2777); null when there is none.
    governing_basis: Optional[str] = None
    governing_name: Optional[str] = None
    bodies: list[Body]


class BodyMeeting(BaseModel):
    meeting_body_id: str
    meeting_title: Optional[str] = None
    meeting_date: Optional[date] = None
    video_id: Optional[str] = None
    video_url: Optional[str] = None
    event_meeting_id: Optional[int] = None


class BodyHeader(BaseModel):
    governing_body_id: str
    body_name: str
    body_type: str
    is_primary: bool
    # #2536: where body_name comes from: observed (its meetings), source (a named source) or default (the usual name for
    # its state and type, not confirmed for this place). Null on a served copy built before #2536.
    name_source: Optional[str] = None
    meeting_count: int
    first_meeting_date: Optional[date] = None
    last_meeting_date: Optional[date] = None
    member_count: int
    unsettled_mayors: list[str] = Field(default_factory=list, description=_UNSETTLED)
    jurisdiction_id: str
    jurisdiction_name: str
    state_code: Optional[str] = None
    state: Optional[str] = None


class BodyDetail(BaseModel):
    body: BodyHeader
    members: list[BodyMember]
    recent_speakers: list[RecentSpeaker]
    meetings: list[BodyMeeting]


_JURISDICTION_SQL = """
    SELECT j.jurisdiction_id, j.name, j.state_code, j.state_name,
           j.governing_jurisdiction_id, j.governing_basis,
           coalesce(nullif(btrim(g.display_name), ''), g.name) AS governing_name
    FROM public.jurisdictions j
    LEFT JOIN public.jurisdictions g ON g.jurisdiction_id = j.governing_jurisdiction_id
    WHERE j.jurisdiction_id = $1 OR j.geoid = $1
    ORDER BY (j.jurisdiction_id = $1) DESC, j.jurisdiction_type
    LIMIT 1
"""

# A served copy built before #2753 has no governing columns: the place still loads, with them null.
_JURISDICTION_SQL_PRE_GOVERNING = """
    SELECT jurisdiction_id, name, state_code, state_name,
           NULL::text AS governing_jurisdiction_id, NULL::text AS governing_basis, NULL::text AS governing_name
    FROM public.jurisdictions
    WHERE jurisdiction_id = $1 OR geoid = $1
    ORDER BY (jurisdiction_id = $1) DESC, jurisdiction_type
    LIMIT 1
"""

# #2536: a body with empty `sources` exists by law but no record names it, so it is not listed. name_source is read
# through to_jsonb so a served copy built before the column still answers (null).
_BODIES_SQL = """
    SELECT governing_body_id, jurisdiction_id, body_name, body_type, is_primary, meeting_count,
           first_meeting_date, last_meeting_date, to_jsonb(governing_body) ->> 'name_source' AS name_source
    FROM public.governing_body
    WHERE jurisdiction_id = $1 AND sources <> ''
    ORDER BY is_primary DESC, meeting_count DESC, body_name
"""

_MEMBERS_SQL = """
    SELECT bm.body_membership_id, bm.governing_body_id, bm.person_id, bm.member_name, bm.role, bm.role_title,
           bm.district, bm.start_date, bm.end_date, bm.is_current, bm.source,
           pg.photo_url, left(nullif(trim(pg.biography), ''), 600) AS biography,
           bms.meetings_read, bms.meetings_spoke
    FROM public.body_membership AS bm
    LEFT JOIN public.person_government AS pg ON pg.person_id = bm.person_id
    LEFT JOIN public.body_member_speaking AS bms
           ON bms.governing_body_id = bm.governing_body_id
          AND bms.body_membership_id = bm.body_membership_id
    WHERE bm.governing_body_id = ANY($1::text[])
      AND (bm.is_current OR bm.end_date >= current_date - 365)
"""

# A served copy built before #4677 has no body_member_speaking table: members still load with null counts.
_MEMBERS_SQL_PRE_SPEAKING = """
    SELECT bm.body_membership_id, bm.governing_body_id, bm.person_id, bm.member_name, bm.role, bm.role_title,
           bm.district, bm.start_date, bm.end_date, bm.is_current, bm.source,
           pg.photo_url, left(nullif(trim(pg.biography), ''), 600) AS biography,
           NULL::integer AS meetings_read, NULL::integer AS meetings_spoke
    FROM public.body_membership AS bm
    LEFT JOIN public.person_government AS pg ON pg.person_id = bm.person_id
    WHERE bm.governing_body_id = ANY($1::text[])
      AND (bm.is_current OR bm.end_date >= current_date - 365)
"""


async def _fetch_members(conn: Any, body_ids: list[str]) -> list[dict[str, Any]]:
    if not body_ids:
        return []
    try:
        return [dict(r) for r in await conn.fetch(_MEMBERS_SQL, body_ids)]
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
        return [dict(r) for r in await conn.fetch(_MEMBERS_SQL_PRE_SPEAKING, body_ids)]

_SPEAKERS_SQL = """
    SELECT governing_body_id, person_id, member_name, role, meetings_heard, last_heard_date,
           last_moment_url, attribution_method
    FROM public.body_recent_speaker
    WHERE governing_body_id = ANY($1::text[])
    ORDER BY last_heard_date DESC NULLS LAST, meetings_heard DESC, member_name
"""

_BODY_SQL = """
    SELECT g.governing_body_id, g.jurisdiction_id, g.body_name, g.body_type, g.is_primary, g.meeting_count,
           g.first_meeting_date, g.last_meeting_date, to_jsonb(g) ->> 'name_source' AS name_source,
           j.name AS jurisdiction_name, j.state_code, j.state_name
    FROM public.governing_body g
    JOIN public.jurisdictions j ON j.jurisdiction_id = g.jurisdiction_id
    WHERE g.governing_body_id = $1
"""

# #2943: the row's own recording wins; a YouTube link is built only for a YouTube-shaped id, never for 'openpublica:<id>'.
_MEETINGS_SQL = """
    SELECT meeting_body_id, meeting_title, meeting_date, video_id,
           COALESCE(video_url, CASE WHEN video_id ~ '^[A-Za-z0-9_-]+$'
                                    THEN 'https://www.youtube.com/watch?v=' || video_id END) AS video_url,
           event_meeting_id
    FROM public.meeting_body
    WHERE governing_body_id = $1
    ORDER BY meeting_date DESC NULLS LAST, meeting_body_id
    LIMIT $2
"""


# Family words. An official's own published biography is shown as they published it, family mentions included (owner,
# 2026-12-17, #4403); a biography that mentions family is flagged (biography_names_family) so it can be reviewed.
_FAMILY = re.compile(
    r"\b(married|wife|husband|spouse|sons?|daughters?|child|children|kids|grand\w*|parents?|mother|father|"
    r"brothers?|sisters?|nephews?|nieces?)\b",
    re.IGNORECASE,
)


def served_biography(text: Optional[str]) -> Optional[str]:
    """The biography as a member card shows it: as published, without a leading "Personal Profile" heading."""
    if not text:
        return None
    body = re.sub(r"^\s*personal profile\s*", "", text, flags=re.IGNORECASE).strip()
    return body or None


def names_family(text: Optional[str]) -> bool:
    """True when the biography mentions the official's family (flagged for review, never hidden for it)."""
    return bool(text and _FAMILY.search(text))


def sort_members(rows: list[dict[str, Any]]) -> list[BodyMember]:
    """Current seats first, then by role (mayor, president ... member, clerk, staff), district, name."""

    def key(r: dict[str, Any]) -> tuple:
        return (not r["is_current"], ROLE_ORDER.get(r["role"], 7), r.get("district") or "~", r["member_name"])

    return [
        BodyMember(**{**{k: r.get(k) for k in BodyMember.model_fields}, "biography": served_biography(r.get("biography")), "biography_names_family": names_family(r.get("biography"))})
        for r in sorted(rows, key=key)
    ]


_NAME_TITLE = re.compile(
    r"^(?:the |hon(?:orable)?\.? |mayor |council ?(?:member|man|woman|person) |councilor |alder(?:man|woman|person)? |commissioner |dr\.? |mrs?\.? |ms\.? )+",
    re.IGNORECASE,
)
_NAME_SUFFIX = {"jr", "sr", "ii", "iii", "iv"}


def _name_key(name: str) -> tuple[str, str]:
    """First and last name, without title, middle name, suffix or accents: "Mayor Knox H. White, Jr." is knox, white."""
    plain = unicodedata.normalize("NFKD", _NAME_TITLE.sub("", " ".join(name.split()))).encode("ascii", "ignore").decode()
    words = [w for w in re.split(r"[^a-z0-9'-]+", plain.lower()) if w and w not in _NAME_SUFFIX] or [name.strip().lower()]
    return words[0], words[-1]


def _seat_number(row: dict[str, Any]) -> Optional[str]:
    found = re.search(r"\d+", row.get("district") or "")
    return found.group() if found else None


def _seat_key(row: dict[str, Any]) -> tuple[str, ...]:
    first, last = _name_key(row["member_name"])
    seat = "mayor" if row["role"] == "mayor" else _seat_number(row)
    return (seat, first[0], last) if seat else (first, last)


def _merge_ids(rows: list[dict[str, Any]], key: Any) -> list[dict[str, Any]]:
    """Give the rows of one person one id and one spelling: those of the row we hold a photo or a biography for."""
    groups: dict[Any, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(key(r), []).append(r)
    chosen: dict[int, dict[str, Any]] = {}
    for same in groups.values():
        ids = {r.get("person_id") for r in same if r.get("person_id")}
        # Two people of one name each hold a numbered district of their own: they stay two.
        if len(ids) > 1 and len({n for r in same if (n := _seat_number(r))}) > 1:
            continue
        best = min(same, key=lambda r: (not r.get("person_id"), not r.get("photo_url"), not r.get("biography"), len(r["member_name"])))
        for r in same:
            chosen[id(r)] = best
    return [
        {**r, "person_id": b.get("person_id"), "member_name": b["member_name"]} if (b := chosen.get(id(r))) else r for r in rows
    ]


def settle_members(rows: list[dict[str, Any]], today: Optional[date] = None) -> tuple[list[dict[str, Any]], list[str]]:
    """One body's rows with each current member under one id, and one mayor (#5595).

    Two sources can hold one person under two ids, and a former mayor can stay on a list with no end date. A body has one
    mayor: when two people are named, the newest term that has begun wins, and with no dates to go by neither is listed and
    both names are returned instead. Rows of ended seats are left as they are.
    """
    today = today or date.today()
    past = [r for r in rows if not r["is_current"]]
    current = _merge_ids([r for r in rows if r["is_current"]], lambda r: _name_key(r["member_name"]))
    # "Ed" and "Edward" in District 2, or "Jim" and "James" as mayor: one seat, one last name, one first letter.
    current = _merge_ids(current, _seat_key)

    names = list(dict.fromkeys(r["member_name"] for r in current if r["role"] == "mayor"))
    if len(names) < 2:
        return current + past, []
    begun = {
        n: max((r["start_date"] for r in current if r["role"] == "mayor" and r["member_name"] == n and r.get("start_date") and r["start_date"] <= today), default=None)
        for n in names
    }
    newest = max((d for d in begun.values() if d), default=None)
    holders = [n for n, d in begun.items() if d == newest] if newest else []
    now = holders[0] if len(holders) == 1 else None
    kept = [r for r in current if r["role"] != "mayor" or r["member_name"] == now]
    return kept + past, [] if now else sorted(names)


def member_count(rows: list[dict[str, Any]]) -> int:
    """Distinct people holding a current seat (one person with two roles counts once)."""
    return len({r.get("person_id") or r["member_name"] for r in rows if r["is_current"]})


def to_speaker(r: dict[str, Any]) -> RecentSpeaker:
    return RecentSpeaker(
        person_id=r.get("person_id"),
        member_name=r["member_name"],
        role=r.get("role"),
        meetings_heard=r["meetings_heard"],
        last_heard_date=r.get("last_heard_date"),
        moment_url=r.get("last_moment_url"),
        attribution_method=r.get("attribution_method"),
    )


def assemble_bodies(
    bodies: list[dict[str, Any]], members: list[dict[str, Any]], speakers: list[dict[str, Any]]
) -> list[Body]:
    by_body_m: dict[str, list[dict[str, Any]]] = {}
    for m in members:
        by_body_m.setdefault(m["governing_body_id"], []).append(m)
    by_body_s: dict[str, list[dict[str, Any]]] = {}
    for s in speakers:
        by_body_s.setdefault(s["governing_body_id"], []).append(s)
    out: list[Body] = []
    for b in bodies:
        ms, unsettled = settle_members(by_body_m.get(b["governing_body_id"], []))
        out.append(
            Body(
                governing_body_id=b["governing_body_id"],
                body_name=b["body_name"],
                body_type=b["body_type"],
                is_primary=b["is_primary"],
                name_source=b.get("name_source"),
                meeting_count=b["meeting_count"],
                first_meeting_date=b.get("first_meeting_date"),
                last_meeting_date=b.get("last_meeting_date"),
                member_count=member_count(ms),
                unsettled_mayors=unsettled,
                members=sort_members(ms),
                recent_speakers=[to_speaker(s) for s in by_body_s.get(b["governing_body_id"], [])],
            )
        )
    return out


@router.get("/jurisdictions/{jurisdiction_id}/bodies", response_model=JurisdictionBodies)
async def get_jurisdiction_bodies(jurisdiction_id: str) -> JurisdictionBodies:
    """The bodies that govern a place, each with members, roles, meeting counts and officials heard recently."""
    with tracer.start_as_current_span("get_jurisdiction_bodies") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    jur = await conn.fetchrow(_JURISDICTION_SQL, jurisdiction_id)
                except asyncpg.exceptions.UndefinedColumnError:
                    jur = await conn.fetchrow(_JURISDICTION_SQL_PRE_GOVERNING, jurisdiction_id)
                if jur is None:
                    raise HTTPException(status_code=404, detail="Unknown jurisdiction")
                bodies = [dict(r) for r in await conn.fetch(_BODIES_SQL, jur["jurisdiction_id"])]
                ids = [b["governing_body_id"] for b in bodies]
                members = await _fetch_members(conn, ids)
                speakers = [dict(r) for r in await conn.fetch(_SPEAKERS_SQL, ids)] if ids else []
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - surface as 500 without internals
            logger.error("jurisdiction bodies query failed for {}: {}", jurisdiction_id, exc)
            raise HTTPException(status_code=500, detail="Failed to load governing bodies")
        span.set_attribute("body_count", len(bodies))
        return JurisdictionBodies(
            jurisdiction_id=jur["jurisdiction_id"],
            jurisdiction_name=jur["name"],
            state_code=jur["state_code"],
            state=jur["state_name"],
            governing_jurisdiction_id=jur.get("governing_jurisdiction_id"),
            governing_basis=jur.get("governing_basis"),
            governing_name=jur.get("governing_name"),
            bodies=assemble_bodies(bodies, members, speakers),
        )


@router.get("/bodies/{governing_body_id}", response_model=BodyDetail)
async def get_body(governing_body_id: str, limit: int = Query(25, ge=1, le=25)) -> BodyDetail:
    """One body: its members and roles, officials heard recently, and its most recent meetings."""
    with tracer.start_as_current_span("get_body") as span:
        span.set_attribute("governing_body_id", governing_body_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(_BODY_SQL, governing_body_id)
                if row is None:
                    raise HTTPException(status_code=404, detail="Unknown body")
                members = await _fetch_members(conn, [governing_body_id])
                speakers = [dict(r) for r in await conn.fetch(_SPEAKERS_SQL, [governing_body_id])]
                meetings = [dict(r) for r in await conn.fetch(_MEETINGS_SQL, governing_body_id, limit)]
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("body query failed for {}: {}", governing_body_id, exc)
            raise HTTPException(status_code=500, detail="Failed to load the body")
        b = dict(row)
        members, unsettled = settle_members(members)
        return BodyDetail(
            body=BodyHeader(
                governing_body_id=b["governing_body_id"],
                body_name=b["body_name"],
                body_type=b["body_type"],
                is_primary=b["is_primary"],
                name_source=b.get("name_source"),
                meeting_count=b["meeting_count"],
                first_meeting_date=b.get("first_meeting_date"),
                last_meeting_date=b.get("last_meeting_date"),
                member_count=member_count(members),
                unsettled_mayors=unsettled,
                jurisdiction_id=b["jurisdiction_id"],
                jurisdiction_name=b["jurisdiction_name"],
                state_code=b.get("state_code"),
                state=b.get("state_name"),
            ),
            members=sort_members(members),
            recent_speakers=[to_speaker(s) for s in speakers],
            meetings=[BodyMeeting(**m) for m in meetings],
        )
