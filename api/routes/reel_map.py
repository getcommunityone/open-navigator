"""The Topic map of Reels (#5525): one meeting's clips by time, theme, place and official, and the same across all towns.

``GET /api/reels/meetings/{event_meeting_id}``, ``GET /api/reels/towns/{jurisdiction_id}`` (#5710: one town's clips from all
its meetings) and ``GET /api/reels/overview``, which with ``place`` counts only a reader's own towns.

All read the clips ``GET /api/reels`` serves (``public.reel``), with the same ``kinds`` (decision clips unless asked
otherwise, #5698) and the same safety filter, so the counts match. The overview also takes the feed's ``theme`` and ``since``,
so a map narrowed to a topic or a date counts what the list holds. A topic clip is not a decision: it has no theme, place or
official, and its recording may have no meeting page. What is added per decision clip:

- ``place``: a road, or the address of a business or public building, that passed the place checks
  (``public.decision_place_label``, #508) and ``may_show`` in ``api/reel_map_rules.py``: never a property that could be a
  home. No coordinates, no pin. ``meeting.latitude`` and ``longitude`` are the town's own point, and the page says so when
  it draws it.
- ``officials``: the offices the record names on the decision (mayor, council member, city manager), never a resident.
  ``name`` is the roster's spelling when the office and the name both match one official on the town's roster. Otherwise it is
  the surname as heard, with ``heard`` true, or null when nothing solid was heard. One person has one name and office on
  every clip of the meeting (``api/reel_officials.py``, #5623).

When no clip of a meeting has a name the roster confirms, ``roster`` lists the town's current officials, and the page says
that is what they are.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Path, Query, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe
from api.home_places import fetch_places
from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.reel_map_rules import in_town, may_show
from api.reel_officials import officials_in_meeting
from api.routes.reels import (
    _COLUMNS,
    _DECISION_LATERAL,
    _SAFE,
    THEME_JOIN,
    KindsParam,
    PlacesParam,
    ReelClip,
    ReelKind,
    ReelTopic,
    _clip,
    _queries,
    add_summary,
    one_or_all,
    parse_kinds,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

ROSTER_LIMIT = 24
#: Above any town's count today (180), so a town's older meetings, where most mapped addresses are, can be chosen.
TOWN_MEETINGS_LIMIT = 300

_MOMENTS_SQL = f"""
    SELECT {_COLUMNS}, d.competing_views::text AS competing_views,
           s.speaker_ids::text AS speaker_ids, p.place_label, p.latitude, p.longitude,
           p.location_is_approximate AS location_is_approximate,
           j.latitude AS town_latitude, j.longitude AS town_longitude, j.area_sq_miles AS town_area
    FROM reel c{_DECISION_LATERAL}
    LEFT JOIN LATERAL (
        SELECT e.competing_views FROM event_decision e
        WHERE e.event_decision_id = c.event_decision_id ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true
    LEFT JOIN decision_speakers s ON s.event_decision_id = c.event_decision_id
    LEFT JOIN decision_place_label p ON p.event_decision_id = c.event_decision_id
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = c.jurisdiction_id
    WHERE c.kind = ANY($2::text[]) AND {_SAFE}"""
_MEETING_SQL = f"""{_MOMENTS_SQL} AND c.event_meeting_id = $1::int
    ORDER BY c.window_start_seconds, c.reel_id
"""
#: A town's clips from every meeting, newest first. $3 is the first meeting date, or null for any.
_TOWN_SQL = f"""{_MOMENTS_SQL} AND c.jurisdiction_id = $1::text AND ($3::date IS NULL OR c.meeting_date >= $3::date)
    ORDER BY c.meeting_date DESC NULLS LAST, c.event_meeting_id DESC NULLS LAST, c.video_id, c.window_start_seconds, c.reel_id
"""
_TOWN_MEETINGS_SQL = f"""
    SELECT c.event_meeting_id, max(c.meeting_date) AS meeting_date, min(c.body_name) AS body_name, count(*) AS moments
    FROM reel c
    WHERE c.jurisdiction_name = $1::text AND c.state_code = $2::text AND c.event_meeting_id IS NOT NULL
      AND c.kind = ANY($3::text[]) AND {_SAFE}
    GROUP BY c.event_meeting_id
    ORDER BY max(c.meeting_date) DESC NULLS LAST, c.event_meeting_id DESC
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


def _also(first: int, *, places: bool = False, since: bool = False) -> str:
    """The places, then the first meeting date, as conditions: ``first`` is the number of the next parameter."""
    also = ""
    if places:
        also += f" AND c.jurisdiction_id = ANY(${first}::text[])"
        first += 1
    return f"{also} AND c.meeting_date >= ${first}::date" if since else also


def _themes_sql(since: bool, places: bool = False) -> str:
    """Clips by theme. $1 is the kinds; the places and the first meeting date follow, when asked for."""
    return f"""
    SELECT d.primary_theme AS theme, count(*) AS moments
    FROM reel c{THEME_JOIN}
    WHERE c.event_decision_id IS NOT NULL AND d.primary_theme IS NOT NULL AND c.kind = ANY($1::text[]) AND {_SAFE}{_also(2, places=places, since=since)}
    GROUP BY 1 ORDER BY 2 DESC, 1
"""


def _topics_sql(since: bool, places: bool = False) -> str:
    """Clips by topic. Only the topic a slug resolves to (the highest id, as ``_DETAIL_SQL`` picks it), so each count is that
    list's ``total``."""
    return f"""
    SELECT ct.query_id AS slug, ct.name, count(*) AS moments
    FROM reel c
    JOIN reel_topic rt ON rt.reel_id = c.reel_id
    JOIN civicsearch_topic ct ON ct.topic_id = rt.topic_id
    WHERE c.kind = ANY($1::text[]) AND {_SAFE}{_also(2, places=places, since=since)}
      AND ct.topic_id = (SELECT max(x.topic_id) FROM civicsearch_topic x WHERE x.query_id = ct.query_id)
    GROUP BY ct.query_id, ct.name
    ORDER BY count(*) DESC, ct.name
"""


def _towns_sql(theme: bool, since: bool, places: bool = False) -> str:
    """Clips by town. The kinds, then the theme, the places and the first meeting date, are the parameters, when asked for.
    ``latest_meeting_id`` opens the meeting's map, which draws decisions, so it is the newest meeting that has one."""
    themed = " AND d.primary_theme = $2::text" if theme else ""
    return f"""
    SELECT c.jurisdiction_name, c.state_code, min(c.state) AS state, max(c.jurisdiction_id) AS jurisdiction_id,
           count(*) AS moments, count(DISTINCT c.video_id) AS meetings, max(c.meeting_date) AS latest_date,
           (array_agg(c.event_meeting_id ORDER BY c.meeting_date DESC NULLS LAST, c.event_meeting_id DESC)
                FILTER (WHERE c.event_meeting_id IS NOT NULL AND c.kind = 'decision'))[1] AS latest_meeting_id,
           (array_agg(c.video_id ORDER BY c.meeting_date DESC NULLS LAST, c.event_meeting_id DESC NULLS LAST, c.video_id))[1]
               AS latest_video_id
    FROM reel c{THEME_JOIN if theme else ""}
    WHERE c.kind = ANY($1::text[]) AND {_SAFE}{themed}{_also(3 if theme else 2, places=places, since=since)}
    GROUP BY c.jurisdiction_name, c.state_code
    ORDER BY max(c.meeting_date) DESC NULLS LAST, count(*) DESC, c.jurisdiction_name
"""


def _span_sql(count_sql: str) -> str:
    """The total, recordings and dates of exactly the clips ``count_sql`` counts."""
    return count_sql.replace(
        "SELECT count(*)",
        "SELECT count(*) AS total, count(DISTINCT c.video_id) AS meetings, min(c.meeting_date) AS first_date, max(c.meeting_date) AS latest_date",
        1,
    )


class MomentPlace(BaseModel):
    label: str
    #: Null when the address has no coordinates in the town: it is listed, not drawn.
    latitude: float | None = None
    longitude: float | None = None
    #: A private home's point is one inside its Census area (#5560).
    location_is_approximate: bool = False


class MapOfficial(BaseModel):
    #: The person: as the town's roster spells it, or the surname as heard (``heard``). Null when only the office is certain.
    name: str | None = None
    role: str
    #: True when the name is as heard in the meeting, not confirmed by the town's roster: its spelling may be wrong (#5623).
    heard: bool = False


class Moment(ReelClip):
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
    #: The town's current officials, only when no moment has a confirmed name; empty when we hold no roster for the town.
    roster: list[MapOfficial]
    #: The town's meetings that have a meeting page and clips of the kinds asked, newest first.
    town_meetings: list[TownMeeting]


class TownMap(BaseModel):
    """One town's clips from every meeting (#5710)."""

    jurisdiction_id: str
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    #: The town's own point. Never the place of a decision.
    latitude: float | None = None
    longitude: float | None = None
    #: Newest meeting first.
    moments: list[Moment]
    #: The town's current officials, only when no moment has a confirmed name.
    roster: list[MapOfficial]


class ThemeCount(BaseModel):
    theme: str
    moments: int


class TownCount(BaseModel):
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    jurisdiction_id: str | None = None
    moments: int
    #: Recordings with clips.
    meetings: int
    #: The newest meeting that has a meeting page; null when none of the town's clips has one.
    latest_meeting_id: int | None
    #: The recording of the town's newest clip.
    latest_video_id: str
    latest_date: str | None = None


class TopicCount(ReelTopic):
    moments: int


class ReelsOverview(BaseModel):
    #: The kinds of clip counted, as ``GET /api/reels`` takes them.
    kinds: list[ReelKind]
    #: The places asked for (#5710). Empty: every town.
    places: list[str]
    #: The clips that can be played with the kinds, places, theme and date asked for: the ``total`` of ``GET /api/reels`` with
    #: the same.
    total: int
    #: The recordings those clips are from, and the dates of the first and the newest one.
    meetings: int
    first_date: str | None = None
    latest_date: str | None = None
    #: Decision clips only: a topic clip has no theme.
    themes: list[ThemeCount]
    #: Most clips first. ``moments`` is the ``total`` of ``GET /api/reels?topic=<slug>`` with the same ``kinds``.
    topics: list[TopicCount]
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


def _place(row: Any) -> MomentPlace | None:
    if not row["place_label"] or not may_show(row):
        return None
    lat, lon = row["latitude"], row["longitude"]
    both = in_town(row)
    return MomentPlace(
        label=row["place_label"],
        latitude=float(lat) if both else None,
        longitude=float(lon) if both else None,
        location_is_approximate=bool(row["location_is_approximate"]),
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


async def _roster(conn: Any, jurisdiction_id: str | None) -> Sequence[Any]:
    return await conn.fetch(_ROSTER_SQL, jurisdiction_id) if jurisdiction_id else []


def _moments(rows: Sequence[Any], town: str | None, roster: Sequence[Any]) -> tuple[list[Moment], list[MapOfficial]]:
    """The clips with their places and officials, and the town's list of officials when no clip has a confirmed name."""
    records = [(_json(r["competing_views"]), _json(r["speaker_ids"])) for r in rows]
    named = officials_in_meeting(records, town, roster)
    if any(o.name and not o.heard for people in named for o in people):
        roster = []
    # A person on the roster twice (two titles) is listed once, with the first.
    by_name = {r["full_name"]: r["title"] for r in reversed(roster)}
    moments = [
        Moment(
            **_clip(r).model_dump(),
            # model_dump leaves out what is never served; the filter still needs it.
            decision_statement=r["decision_statement"],
            place=_place(r),
            officials=[MapOfficial(name=o.name, role=o.role, heard=o.heard) for o in people],
        )
        for r, people in zip(rows, named, strict=True)
    ]
    return moments, [
        MapOfficial(name=r["full_name"], role=by_name[r["full_name"]])
        for r in roster
        if by_name.get(r["full_name"]) == r["title"]
    ]


@router.get("/overview", response_model=ReelsOverview)
async def reels_overview(
    response: Response,
    kinds: KindsParam = "decision",
    place: PlacesParam = None,
    theme: str | None = Query(
        None, min_length=1, max_length=120, description="Optional theme, as this route lists it: narrows the total and the towns."
    ),
    since: date | None = Query(None, description="Optional first meeting date, YYYY-MM-DD: only meetings on or after it."),
) -> ReelsOverview:
    """Playable clips of the kinds asked, counted by theme, by topic and by town, newest town first: every town's, or those of
    the places asked for. The themes and topics follow the places and the date, not the theme."""
    asked = parse_kinds(kinds)
    # Several places are a reader's own list, and the answer repeats it: never stored anywhere (#5947).
    if len(place or []) > 1:
        response.headers["Cache-Control"] = "no-store"
    # The feed's own count, so the two can't differ.
    count_sql, _, count_params = _queries(None, one_or_all(place), theme, kinds=asked, since=since)
    with tracer.start_as_current_span("reels-overview") as span:
        span.set_attribute("reels.kinds", ",".join(asked))
        span.set_attribute("reels.theme", theme or "")
        span.set_attribute("reels.since", since.isoformat() if since else "")
        # Several places are a reader's own list: only how many (reader privacy).
        span.set_attribute("reels.places", len(place or []))
        narrow = {"since": since is not None, "places": bool(place)}
        narrowed = [*([place] if place else []), *([since] if since else [])]
        try:
            pool = await get_db_pool()

            async def _fetch_row(sql: str, *args: Any) -> Any:
                async with pool.acquire() as c:
                    return await c.fetchrow(sql, *args)

            async def _fetch_all(sql: str, *args: Any) -> list[Any]:
                async with pool.acquire() as c:
                    return list(await c.fetch(sql, *args))

            held, themes, topics, towns = await asyncio.gather(
                _fetch_row(_span_sql(count_sql), *count_params),
                _fetch_all(_themes_sql(**narrow), asked, *narrowed),
                _fetch_all(_topics_sql(**narrow), asked, *narrowed),
                _fetch_all(
                    _towns_sql(theme is not None, **narrow),
                    asked,
                    *([theme] if theme is not None else []),
                    *narrowed,
                ),
            )
            total = held["total"] if held and "total" in held else 0
        except Exception as exc:
            raise _unavailable(span, exc, "overview") from exc
        span.set_attribute("reels.towns", len(towns))
        return ReelsOverview(
            kinds=asked,
            places=place or [],
            total=int(total or 0),
            meetings=held["meetings"],
            first_date=_iso(held["first_date"]),
            latest_date=_iso(held["latest_date"]),
            themes=[ThemeCount(theme=r["theme"], moments=r["moments"]) for r in themes],
            topics=[TopicCount(slug=r["slug"], name=r["name"], moments=r["moments"]) for r in topics],
            towns=[
                TownCount(
                    jurisdiction_name=r["jurisdiction_name"],
                    state_code=r["state_code"],
                    state=r["state"],
                    jurisdiction_id=r["jurisdiction_id"],
                    moments=r["moments"],
                    meetings=r["meetings"],
                    latest_meeting_id=r["latest_meeting_id"],
                    latest_video_id=r["latest_video_id"],
                    latest_date=_iso(r["latest_date"]),
                )
                for r in towns
            ],
        )


@router.get("/towns/{jurisdiction_id}", response_model=TownMap)
async def reels_town(
    jurisdiction_id: str = Path(..., min_length=1, max_length=120),
    kinds: KindsParam = "decision",
    since: date | None = Query(None, description="Optional first meeting date, YYYY-MM-DD: only meetings on or after it."),
) -> TownMap:
    """One town's clips from all its meetings, with their themes, checked addresses and the officials on record (#5710). 404
    when it has no clip of the kinds and dates asked."""
    asked = parse_kinds(kinds)
    with tracer.start_as_current_span("reels-town") as span:
        span.set_attribute("reels.kinds", ",".join(asked))
        span.set_attribute("reels.since", since.isoformat() if since else "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = [r for r in await fetch_places(conn, _TOWN_SQL, jurisdiction_id, asked, since) if _is_safe(r)]
                if not rows:
                    raise HTTPException(status_code=404, detail="No clips from this town.")
                roster = await _roster(conn, jurisdiction_id)
        except HTTPException:
            raise
        except Exception as exc:
            raise _unavailable(span, exc, "town") from exc

        span.set_attribute("reels.moments", len(rows))
        head = rows[0]
        moments, listed = _moments(rows, head["jurisdiction_name"], roster)
        add_summary(moments)
        return await redact_response(
            TownMap(
                jurisdiction_id=jurisdiction_id,
                jurisdiction_name=head["jurisdiction_name"],
                state_code=head["state_code"],
                state=head["state"],
                latitude=_number(head["town_latitude"]),
                longitude=_number(head["town_longitude"]),
                moments=moments,
                roster=listed,
            ),
            SNIPPET_FIELDS | {"outcome"},
        )


@router.get("/meetings/{event_meeting_id}", response_model=MeetingMap)
async def reels_meeting(
    event_meeting_id: int = Path(..., ge=1, le=2_147_483_647),
    kinds: KindsParam = "decision",
) -> MeetingMap:
    """One meeting's clips with their themes, checked addresses and the officials on record. 404 when it has no clip of the
    kinds asked."""
    asked = parse_kinds(kinds)
    with tracer.start_as_current_span("reels-meeting") as span:
        span.set_attribute("reels.meeting", event_meeting_id)
        span.set_attribute("reels.kinds", ",".join(asked))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = [
                    r
                    for r in await fetch_places(conn, _MEETING_SQL, event_meeting_id, asked)
                    if _is_safe(r)
                ]
                if not rows:
                    raise HTTPException(
                        status_code=404, detail="No clips from this meeting."
                    )
                # A decision's row heads the answer when there is one: it names the body more often than a topic clip does.
                head = next((r for r in rows if r["kind"] == "decision"), rows[0])
                town, state_code = head["jurisdiction_name"], head["state_code"]
                roster = await _roster(conn, head["jurisdiction_id"])
                meetings = (
                    await conn.fetch(_TOWN_MEETINGS_SQL, town, state_code, asked)
                    if town and state_code
                    else []
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise _unavailable(span, exc, "meeting") from exc

        span.set_attribute("reels.moments", len(rows))
        moments, roster = _moments(rows, town, roster)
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
            moments=moments,
            roster=roster,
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
        add_summary(answer.moments)
        return await redact_response(answer, SNIPPET_FIELDS | {"outcome"})
