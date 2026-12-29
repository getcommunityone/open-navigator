"""The Topic map of Reels (#5525): one meeting's clips by time, theme, place and official, and the same across all towns.

``GET /api/reels/meetings/{event_meeting_id}`` and ``GET /api/reels/overview``.

Both read the clips ``GET /api/reels`` serves (``public.decision_clip``), with the same safety filter, so the counts match.
What is added per clip:

- ``theme``: the reading's own theme of the decision (``event_decision.primary_theme``).
- ``place``: only an address that passed the place checks (``public.decision_place_label``, #508) and that the site's
  own privacy filter would leave in a sentence with the headline: a business or a public place, never a property that
  could be a home. No coordinates, no pin. Coordinates outside the town are dropped too: the address lookup can match
  the same street in the next town (#5528). ``meeting.latitude`` and ``longitude`` are the town's own point, and the page
  says so when it draws it.
- ``officials``: public officials the record names on the decision, never a resident (AGENTS.md, "Privacy and data
  ethics"). The names come from an AI reading of captions, which mishears names, so one is kept only when the town's
  roster has it, or when the same name and office are on at least ``MIN_DECISIONS`` of the town's clips.

When no clip of a meeting names an official, ``roster`` lists the town's current ones, and the page says that is what
they are.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from datetime import date
from typing import Any

from core_lib.privacy.names import ADDRESS_MASK
from fastapi import APIRouter, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe
from api.privacy_redaction import SNIPPET_FIELDS, redact_response, redact_text
from api.routes.decision_people import (
    OfficialIndex,
    decision_people,
    is_school_board,
    load_officials,
)
from api.routes.reels import _COLUMNS, _SAFE, THEME_JOIN, ReelClip, _clip
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

#: How many of a town's clips must name the same person with the same office before the name is shown.
MIN_DECISIONS = 2
#: Offices shown: elected members and the heads who speak for a government. "Staff", "Police" and "Officer" are left out:
#: the reading uses them for anyone who works there, and the names it gives with them are the least reliable.
SHOWN_OFFICES = frozenset({
    "Mayor", "Deputy Mayor", "Council President", "Councilmember", "Council Member", "Councilor", "Councilman",
    "Councilwoman", "Alderman", "Select Board Member", "Commissioner", "Supervisor", "Chair", "Vice Chair",
    "City Manager", "City Administrator", "Town Administrator", "County Administrator", "City Attorney",
    "County Attorney", "City Clerk", "Town Clerk", "County Clerk", "Police Chief", "Fire Chief", "Sheriff",
})  # fmt: skip
#: Words the reading leaves on the end of a name when it means a job ("Tracy Miller Assistant").
_NOT_IN_A_NAME = frozenset({
    "assistant", "deputy", "interim", "former", "acting", "finance", "communications", "development", "planning",
    "parks", "executive", "division", "facilities", "committee", "department", "senior", "water", "highway", "tax",
})  # fmt: skip
ROSTER_LIMIT = 24
#: Above any town's count today (180), so a town's older meetings, where most mapped addresses are, can be chosen.
TOWN_MEETINGS_LIMIT = 300

_MEETING_SQL = f"""
    SELECT {_COLUMNS}, d.primary_theme, d.jurisdiction_type, d.competing_views::text AS competing_views,
           s.speaker_ids::text AS speaker_ids, p.place_label, p.latitude, p.longitude,
           j.latitude AS town_latitude, j.longitude AS town_longitude, j.area_sq_miles AS town_area
    FROM decision_clip c
    LEFT JOIN LATERAL (
        SELECT e.primary_theme, e.jurisdiction_type, e.competing_views FROM event_decision e
        WHERE e.event_decision_id = c.event_decision_id ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true
    LEFT JOIN decision_speakers s ON s.event_decision_id = c.event_decision_id
    LEFT JOIN decision_place_label p ON p.event_decision_id = c.event_decision_id
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = c.jurisdiction_id
    WHERE c.event_meeting_id = $1::int AND {_SAFE}
    ORDER BY c.window_start_seconds, c.event_decision_id
"""
_TOWN_NAMES_SQL = f"""
    SELECT c.event_decision_id, c.headline, d.jurisdiction_type, d.competing_views::text AS competing_views,
           s.speaker_ids::text AS speaker_ids
    FROM decision_clip c
    JOIN LATERAL (
        SELECT e.jurisdiction_type, e.competing_views FROM event_decision e
        WHERE e.event_decision_id = c.event_decision_id ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true
    LEFT JOIN decision_speakers s ON s.event_decision_id = c.event_decision_id
    WHERE c.jurisdiction_name = $1::text AND c.state_code = $2::text AND {_SAFE}
"""
_TOWN_MEETINGS_SQL = f"""
    SELECT c.event_meeting_id, c.meeting_date, min(c.body_name) AS body_name, count(*) AS moments
    FROM decision_clip c
    WHERE c.jurisdiction_name = $1::text AND c.state_code = $2::text AND {_SAFE}
    GROUP BY c.event_meeting_id, c.meeting_date
    ORDER BY c.meeting_date DESC NULLS LAST, c.event_meeting_id DESC
    LIMIT {TOWN_MEETINGS_LIMIT}
"""
#: The people who sit on the town's governing body and its mayor, not its boards and staff.
_ROSTER_SQL = f"""
    SELECT full_name, title FROM person_government
    WHERE jurisdiction_id = $1::text AND office IN ('government', 'county') AND coalesce(is_current, true)
      AND title ~* '^(mayor|vice mayor|deputy mayor|(city |town |county )?council|alder|(county )?commissioner|select|(county )?supervisor)'
    ORDER BY (title ~* '^mayor$') DESC, (title ~* 'president|chair') DESC, (title ~* 'mayor') DESC, full_name
    LIMIT {ROSTER_LIMIT}
"""
_THEMES_SQL = f"""
    SELECT d.primary_theme AS theme, count(*) AS moments
    FROM decision_clip c{THEME_JOIN}
    WHERE d.primary_theme IS NOT NULL AND {_SAFE}
    GROUP BY 1 ORDER BY 2 DESC, 1
"""
_TOWNS_SQL = f"""
    SELECT c.jurisdiction_name, c.state_code, min(c.state) AS state, max(c.jurisdiction_id) AS jurisdiction_id,
           count(*) AS moments, count(DISTINCT c.event_meeting_id) AS meetings, max(c.meeting_date) AS latest_date,
           (array_agg(c.event_meeting_id ORDER BY c.meeting_date DESC NULLS LAST, c.event_meeting_id DESC))[1] AS latest_meeting_id
    FROM decision_clip c
    WHERE {_SAFE}
    GROUP BY c.jurisdiction_name, c.state_code
    ORDER BY max(c.meeting_date) DESC NULLS LAST, count(*) DESC, c.jurisdiction_name
"""


class MomentPlace(BaseModel):
    label: str
    #: Null when the address has no coordinates in the town: it is listed, not drawn.
    latitude: float | None = None
    longitude: float | None = None


class MapOfficial(BaseModel):
    name: str
    role: str | None = None


class Moment(ReelClip):
    theme: str | None = None
    place: MomentPlace | None = None
    officials: list[MapOfficial] = Field(default_factory=list)


class MapMeeting(BaseModel):
    event_meeting_id: int
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    body_name: str | None = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    meeting_date: str | None = None
    video_id: str
    #: The town's own point, for a map of where the town is. Never the place of a decision.
    latitude: float | None = None
    longitude: float | None = None


class TownMeeting(BaseModel):
    event_meeting_id: int
    meeting_date: str | None = None
    body_name: str | None = None
    moments: int


class MeetingMap(BaseModel):
    meeting: MapMeeting
    #: The meeting's clips, in the order they happened.
    moments: list[Moment]
    #: The town's current officials, only when no moment names one; empty when we hold no roster for the town.
    roster: list[MapOfficial]
    #: The town's meetings that have clips, newest first.
    town_meetings: list[TownMeeting]


class ThemeCount(BaseModel):
    theme: str
    moments: int


class TownCount(BaseModel):
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    jurisdiction_id: str | None = None
    moments: int
    meetings: int
    latest_meeting_id: int
    latest_date: str | None = None


class ReelsOverview(BaseModel):
    #: Every clip that can be played: the ``total`` of ``GET /api/reels``.
    total: int
    themes: list[ThemeCount]
    towns: list[TownCount]


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _number(x: Any) -> float | None:
    return None if x is None else float(x)


def _json(raw: Any) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def named_officials(
    row: Any,
    jurisdiction_name: str | None,
    state_code: str | None,
    officials: OfficialIndex | None,
) -> list[dict[str, Any]]:
    """The officials one decision's record names, each once, with an office we show and a first and last name."""
    people = decision_people(
        _json(row["competing_views"]),
        speakers=_json(row["speaker_ids"]),
        jurisdiction_name=jurisdiction_name,
        state_code=state_code,
        school_board=is_school_board(
            row["headline"], jurisdiction_type=row["jurisdiction_type"]
        ),
        officials=officials,
    )
    out: list[dict[str, Any]] = []
    for p in (*people["supported_by"], *people["opposed_by"], *people["spoke_on_it"]):
        on_roster = p.get("attribution_tier") == "high"
        words = str(p["name"]).split()
        if p["kind"] != "official" or (
            not on_roster and p.get("role") not in SHOWN_OFFICES
        ):
            continue
        if not on_roster and (
            len(words) < 2 or any(w.lower() in _NOT_IN_A_NAME for w in words)
        ):
            continue
        out.append({"name": p["name"], "role": p.get("role"), "on_roster": on_roster})
    return out


def confirmed(
    names: Iterable[tuple[str, dict[str, Any]]],
) -> set[tuple[str, str | None]]:
    """(name, office) pairs to show: on the town's roster, or on at least ``MIN_DECISIONS`` different decisions."""
    seen: dict[tuple[str, str | None], set[str]] = {}
    keep: set[tuple[str, str | None]] = set()
    for decision_id, p in names:
        key = (p["name"], p["role"])
        seen.setdefault(key, set()).add(decision_id)
        if p["on_roster"] or len(seen[key]) >= MIN_DECISIONS:
            keep.add(key)
    return keep


def in_town(row: Any) -> bool:
    """Whether the coordinates are near enough to the town's own point to be in it: within twice the radius of a circle
    of the town's area. False when we can't check, so a doubtful address is listed without a pin."""
    needed = ("latitude", "longitude", "town_latitude", "town_longitude", "town_area")
    if any(row[k] is None for k in needed):
        return False
    lat, lon, town_lat, town_lon, area = (float(row[k]) for k in needed)
    miles_per_degree = 69.0
    north = (lat - town_lat) * miles_per_degree
    east = (lon - town_lon) * miles_per_degree * math.cos(math.radians(town_lat))
    return math.hypot(north, east) <= 2 * math.sqrt(area / math.pi)


def may_show(row: Any) -> bool:
    """Whether the privacy filter would leave this address beside this headline (privacy-and-data-ethics.md, "Names and
    addresses in quoted meeting text"). A demolition order or a variance could be about somebody's home, so its address
    goes; "outdoor seating for a bar at ..." keeps it. When the headline's own address is masked, so is this one."""
    street = str(row["place_label"]).split(",")[0]
    sentence = redact_text(
        f"{row['headline']} at {street}",
        row["state_code"],
        row["jurisdiction_name"],
        school=False,
    )
    return ADDRESS_MASK not in (sentence or ADDRESS_MASK)


def _place(row: Any) -> MomentPlace | None:
    if not row["place_label"] or not may_show(row):
        return None
    lat, lon = row["latitude"], row["longitude"]
    both = in_town(row)
    return MomentPlace(
        label=row["place_label"],
        latitude=float(lat) if both else None,
        longitude=float(lon) if both else None,
    )


def _is_safe(r: Any) -> bool:
    return not is_unsafe(
        r["headline"], r["body_name"], r["jurisdiction_name"], r["outcome"]
    )


def _unavailable(span: Any, exc: Exception, what: str) -> HTTPException:
    logger.exception("reels topic map: {} failed", what)
    span.record_exception(exc)
    # A failed query is not "nothing here" (#816).
    return HTTPException(
        status_code=503, detail="The topic map is unavailable right now."
    )


@router.get("/overview", response_model=ReelsOverview)
async def reels_overview() -> ReelsOverview:
    """Every playable clip counted by theme and by town, newest town first."""
    with tracer.start_as_current_span("reels-overview") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                total = await conn.fetchval(
                    f"SELECT count(*) FROM decision_clip c WHERE {_SAFE}"
                )
                themes = await conn.fetch(_THEMES_SQL)
                towns = await conn.fetch(_TOWNS_SQL)
        except Exception as exc:
            raise _unavailable(span, exc, "overview") from exc
        span.set_attribute("reels.towns", len(towns))
        return ReelsOverview(
            total=int(total or 0),
            themes=[ThemeCount(theme=r["theme"], moments=r["moments"]) for r in themes],
            towns=[
                TownCount(
                    jurisdiction_name=r["jurisdiction_name"],
                    state_code=r["state_code"],
                    state=r["state"],
                    jurisdiction_id=r["jurisdiction_id"],
                    moments=r["moments"],
                    meetings=r["meetings"],
                    latest_meeting_id=r["latest_meeting_id"],
                    latest_date=_iso(r["latest_date"]),
                )
                for r in towns
            ],
        )


@router.get("/meetings/{event_meeting_id}", response_model=MeetingMap)
async def reels_meeting(
    event_meeting_id: int = Path(..., ge=1, le=2_147_483_647),
) -> MeetingMap:
    """One meeting's clips with their themes, checked addresses and named officials. 404 when it has no clip."""
    with tracer.start_as_current_span("reels-meeting") as span:
        span.set_attribute("reels.meeting", event_meeting_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = [
                    r
                    for r in await conn.fetch(_MEETING_SQL, event_meeting_id)
                    if _is_safe(r)
                ]
                if not rows:
                    raise HTTPException(
                        status_code=404, detail="No clips from this meeting."
                    )
                head = rows[0]
                town, state_code = head["jurisdiction_name"], head["state_code"]
                officials = await load_officials(conn, [(state_code, town)])
                named = [
                    (r["event_decision_id"], p)
                    for r in rows
                    for p in named_officials(r, town, state_code, officials)
                ]
                show: set[tuple[str, str | None]] = set()
                if named:
                    # A name heard once in one meeting may be a mishearing: look for it on the town's other clips.
                    town_rows = await conn.fetch(_TOWN_NAMES_SQL, town, state_code)
                    show = confirmed(
                        (r["event_decision_id"], p)
                        for r in town_rows
                        for p in named_officials(r, town, state_code, officials)
                    )
                by_decision: dict[str, list[MapOfficial]] = {}
                for decision_id, p in named:
                    if (p["name"], p["role"]) in show:
                        by_decision.setdefault(decision_id, []).append(
                            MapOfficial(name=p["name"], role=p["role"])
                        )
                roster = []
                if not by_decision and head["jurisdiction_id"]:
                    roster = await conn.fetch(_ROSTER_SQL, head["jurisdiction_id"])
                meetings = (
                    await conn.fetch(_TOWN_MEETINGS_SQL, town, state_code)
                    if town and state_code
                    else []
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise _unavailable(span, exc, "meeting") from exc

        span.set_attribute("reels.moments", len(rows))
        span.set_attribute("reels.officials", len(show))
        # A person on the roster twice (two titles) is listed once, with the first.
        by_name = {r["full_name"]: r["title"] for r in reversed(roster)}
        answer = MeetingMap(
            meeting=MapMeeting(
                event_meeting_id=event_meeting_id,
                jurisdiction_id=head["jurisdiction_id"],
                jurisdiction_name=town,
                state_code=state_code,
                state=head["state"],
                body_name=head["body_name"],
                meeting_date=_iso(head["meeting_date"]),
                video_id=head["video_id"],
                latitude=_number(head["town_latitude"]),
                longitude=_number(head["town_longitude"]),
            ),
            moments=[
                Moment(
                    **_clip(r).model_dump(),
                    theme=r["primary_theme"],
                    place=_place(r),
                    officials=by_decision.get(r["event_decision_id"], []),
                )
                for r in rows
            ],
            roster=[
                MapOfficial(name=r["full_name"], role=by_name[r["full_name"]])
                for r in roster
                if by_name.get(r["full_name"]) == r["title"]
            ],
            town_meetings=[
                TownMeeting(
                    event_meeting_id=r["event_meeting_id"],
                    meeting_date=_iso(r["meeting_date"]),
                    body_name=r["body_name"],
                    moments=r["moments"],
                )
                for r in meetings
                if not is_unsafe(r["body_name"])
            ],
        )
        return await redact_response(answer, SNIPPET_FIELDS | {"outcome"})
