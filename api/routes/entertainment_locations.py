"""
Venues and parks for the Entertainment map's "Venues and parks" locations layer (#3978), grouped on the server like
the camera (#2308) and health center (#2960) layers.

``GET /api/entertainment/locations?bbox=west,south,east,north&zoom=&state=&kind=``
    The places in ``public.entertainment_location`` (one row per OpenStreetMap feature: a music venue, an arena or
    stadium, or a park) inside the visible box, grouped in the database on a Web Mercator grid of about 60 screen pixels
    at ``zoom``, separately for each ``location_kind`` so a group never mixes music venues and parks. A cell with several
    places of one kind is one entry in ``clusters`` (its kind, count and mean position); a cell with one place is one
    entry in ``points`` with its name, kind, town and OpenStreetMap link. The browser never receives every place, only
    at most a few thousand features, whatever the zoom.

``GET /api/entertainment/location-states``
    One row per state: how many music venues, arenas or stadiums, and parks are mapped in it. The national map's circles.

``kind`` narrows to one ``location_kind`` (``music_venue``, ``arena_or_stadium`` or ``park``); ``state`` to one state.

Every answer carries the ODbL credit (``© OpenStreetMap contributors``) and what coverage leaves out, so the layer can
show both wherever its dots show. Until the mart is published the route answers 200 with ``available: false`` and no
places: never a stand-in dot.

A single place's ``meeting_count`` is the number of distinct meetings that name it (#4135), from the mart's one-to-one
match to ``public_venue``. It is null when the place has no clear match, never 0 for "no match". Until the mart has the
column, the route still serves places, with every ``meeting_count`` null.
"""

from __future__ import annotations

import time
from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.alpr_camera_points import MAX_ZOOM, cell_degrees, parse_bbox
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/entertainment", tags=["entertainment"])
tracer = trace.get_tracer(__name__)

LocationKind = Literal["music_venue", "arena_or_stadium", "park"]
KIND_LABEL: dict[str, str] = {
    "music_venue": "Music venue",
    "arena_or_stadium": "Arena or stadium",
    "park": "Park",
}
ATTRIBUTION = "© OpenStreetMap contributors"
ATTRIBUTION_URL = "https://www.openstreetmap.org/copyright"
COVERAGE_NOTE = (
    "OpenStreetMap is mapped by volunteers: small or new venues, and bars that host bands, are often missing, and park "
    "mapping varies by county. A count of places is a count of what is mapped, not of what exists."
)
# From this zoom in (street level) every place is its own feature.
INDIVIDUAL_ZOOM = 15
_CACHE_TTL_S = 600
_CACHE_MAX = 512
_cache: dict[tuple, tuple[float, EntertainmentLocations]] = {}


class LocationCluster(BaseModel):
    location_kind: LocationKind
    lat: float
    lon: float
    count: int


class LocationPoint(BaseModel):
    entertainment_location_id: str
    name: str
    location_kind: LocationKind
    kind_label: str
    town: str | None = Field(
        None, description="The jurisdiction the place is in, when matched."
    )
    state_code: str | None = None
    source_url: str | None = Field(None, description="The place's OpenStreetMap page.")
    meeting_count: int | None = Field(
        None,
        description="Distinct meetings that name the place (#4135); null when it has no clear venue match.",
    )
    lat: float
    lon: float


class EntertainmentLocations(BaseModel):
    available: bool = Field(
        False, description="False until public.entertainment_location is published."
    )
    state_code: str | None = None
    kind: LocationKind | None = None
    zoom: int = 0
    total: int = 0
    attribution: str = ATTRIBUTION
    attribution_url: str = ATTRIBUTION_URL
    coverage_note: str = COVERAGE_NOTE
    clusters: list[LocationCluster] = []
    points: list[LocationPoint] = []


# $1..$4 bbox (w, s, e, n), $5 cell degrees, $6 state or null, $7 kind or null. Mercator y keeps cells square on screen.
_LOCATIONS_SQL_TEMPLATE = """
    SELECT e.location_kind, count(*) AS n, avg(e.latitude) AS lat, avg(e.longitude) AS lon,
           CASE WHEN count(*) = 1 THEN min(e.entertainment_location_id) END AS entertainment_location_id,
           CASE WHEN count(*) = 1 THEN min(e.name) END AS name,
           CASE WHEN count(*) = 1 THEN min(j.name) END AS town,
           CASE WHEN count(*) = 1 THEN min(e.state_code) END AS state_code,
           CASE WHEN count(*) = 1 THEN min(e.source_url) END AS source_url{meeting_count}
    FROM entertainment_location AS e
    LEFT JOIN jurisdictions AS j ON j.jurisdiction_id = e.jurisdiction_id
    WHERE e.latitude IS NOT NULL AND e.longitude IS NOT NULL
      AND e.longitude BETWEEN $1 AND $3 AND e.latitude BETWEEN $2 AND $4
      AND ($6::text IS NULL OR e.state_code = $6::text)
      AND ($7::text IS NULL OR e.location_kind = $7::text)
    GROUP BY e.location_kind,
             floor(e.longitude / $5),
             floor(ln(tan(pi() / 4 + radians(e.latitude) / 2)) * 180 / pi() / $5)
    ORDER BY n DESC
    LIMIT 5000
"""
# The matched venue's meeting count (#4135). Until the mart has the column, _LOCATIONS_SQL_NO_COUNT serves the places.
_LOCATIONS_SQL = _LOCATIONS_SQL_TEMPLATE.replace(
    "{meeting_count}",
    ",\n           CASE WHEN count(*) = 1 THEN min(e.venue_meeting_count) END AS meeting_count",
)
_LOCATIONS_SQL_NO_COUNT = _LOCATIONS_SQL_TEMPLATE.replace("{meeting_count}", "")


def _cell(zoom: int) -> float:
    return 1e-7 if zoom >= INDIVIDUAL_ZOOM else cell_degrees(zoom)


def _meeting_count(r) -> int | None:
    """The matched venue's meeting count, or None when there is no match or the column isn't served yet."""
    try:
        v = r["meeting_count"]
    except (KeyError, IndexError):
        return None
    return int(v) if v is not None else None


def build_locations(
    rows, state_code: str | None, kind: str | None, zoom: int
) -> EntertainmentLocations:
    """Rows of (kind, cell) groups into clusters and single points; a row of an unknown kind is skipped."""
    out = EntertainmentLocations(
        available=True, state_code=state_code, kind=kind, zoom=zoom
    )
    for r in rows:
        k = r["location_kind"]
        if k not in KIND_LABEL:
            continue
        n = int(r["n"])
        lat, lon = round(float(r["lat"]), 5), round(float(r["lon"]), 5)
        out.total += n
        if n == 1:
            url = r["source_url"]
            out.points.append(
                LocationPoint(
                    entertainment_location_id=r["entertainment_location_id"],
                    name=r["name"],
                    location_kind=k,
                    kind_label=KIND_LABEL[k],
                    town=r["town"],
                    state_code=r["state_code"],
                    source_url=url
                    if url and url.startswith(("https://", "http://"))
                    else None,
                    meeting_count=_meeting_count(r),
                    lat=lat,
                    lon=lon,
                )
            )
        else:
            out.clusters.append(
                LocationCluster(location_kind=k, lat=lat, lon=lon, count=n)
            )
    return out


@router.get("/locations", response_model=EntertainmentLocations)
async def entertainment_locations(
    bbox: str = Query(..., description="west,south,east,north in degrees."),
    zoom: int = Query(..., ge=0, le=MAX_ZOOM, description="The map's zoom level."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    kind: LocationKind | None = Query(
        None, description="music_venue, arena_or_stadium or park; all when left out."
    ),
) -> EntertainmentLocations:
    """Music venues, arenas and parks in the visible box, grouped by kind on the server. Never every place at once."""
    state_code = _state_code(state)
    try:
        w, s, e, n = parse_bbox(bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"bbox: {exc}") from exc
    key = (round(w, 2), round(s, 2), round(e, 2), round(n, 2), zoom, state_code, kind)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("entertainment.locations") as span:
        span.set_attribute("entertainment.state", state_code or "")
        span.set_attribute("entertainment.kind", kind or "all")
        span.set_attribute("entertainment.zoom", zoom)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                args = (w, s, e, n, _cell(zoom), state_code, kind)
                try:
                    rows = await conn.fetch(_LOCATIONS_SQL, *args)
                except asyncpg.exceptions.UndefinedColumnError:
                    # The mart is published but not rebuilt with venue_meeting_count yet (#4135).
                    rows = await conn.fetch(_LOCATIONS_SQL_NO_COUNT, *args)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning(
                "entertainment locations: relation not published yet ({})", exc
            )
            span.set_attribute("entertainment.available", False)
            return EntertainmentLocations(state_code=state_code, kind=kind, zoom=zoom)
        except Exception as exc:
            logger.exception("entertainment locations failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="Venues and parks are unavailable right now."
            ) from exc
        out = build_locations(rows, state_code, kind, zoom)
        span.set_attribute(
            "entertainment.features", len(out.clusters) + len(out.points)
        )
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out


class LocationStateCount(BaseModel):
    state_code: str
    total: int
    music_venues: int
    arenas_or_stadiums: int
    parks: int


class LocationStateCounts(BaseModel):
    available: bool = Field(
        False, description="False until public.entertainment_location is published."
    )
    attribution: str = ATTRIBUTION
    attribution_url: str = ATTRIBUTION_URL
    coverage_note: str = COVERAGE_NOTE
    states: list[LocationStateCount] = []


_STATES_SQL = """
    SELECT state_code, count(*) AS total,
           count(*) FILTER (WHERE location_kind = 'music_venue') AS music_venues,
           count(*) FILTER (WHERE location_kind = 'arena_or_stadium') AS arenas_or_stadiums,
           count(*) FILTER (WHERE location_kind = 'park') AS parks
    FROM entertainment_location
    GROUP BY state_code
    ORDER BY total DESC, state_code
"""


@router.get("/location-states", response_model=LocationStateCounts)
async def entertainment_location_states() -> LocationStateCounts:
    """Mapped music venues, arenas and parks per state: a count of what OpenStreetMap holds, not of what exists."""
    with tracer.start_as_current_span("entertainment.location-states") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_STATES_SQL)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning("entertainment location states: not published yet ({})", exc)
            return LocationStateCounts()
        except Exception as exc:
            logger.exception("entertainment location states failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Venue and park counts are unavailable right now.",
            ) from exc
        return LocationStateCounts(
            available=True,
            states=[
                LocationStateCount(**{k: r[k] for k in LocationStateCount.model_fields})
                for r in rows
            ],
        )
