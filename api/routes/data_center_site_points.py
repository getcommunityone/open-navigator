"""
Data center site points (#2233): every mapped site, lean, for a topic map's "Data center locations" layer.

``GET /api/data-centers/site-points?state=``
    Sites from ``public.data_center_site`` (US Data Center Registry and Epoch AI, CC BY 4.0) with coordinates and a live
    status (operating, under construction, planned), with only what a map marker needs: id, name, status, coordinates,
    operator, state, source and licence. No limit, so the national map can draw every site (about 2,300); ``/sites`` stays
    the full, paged record. A relation not published yet answers 200 with ``available: false``.
"""

from __future__ import annotations

import json
import time
from datetime import date

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/data-centers", tags=["data-centers"])
tracer = trace.get_tracer(__name__)


class SitePoint(BaseModel):
    id: str
    name: str
    status: str
    latitude: float
    longitude: float
    operator: str | None = None
    state_code: str | None = None
    source_name: str | None = None
    license: str | None = None
    # For the street map's pin popup (#2279): the place, the street address when the source gives one, the source page.
    city: str | None = None
    address: str | None = None
    # #3482: true for the nearest street address looked up once from the site's point (shown as "Near ..."),
    # false for the source's own; address_source says where it came from (credit an OpenStreetMap one).
    address_approximate: bool | None = None
    address_source: str | None = None
    source_url: str | None = None
    # For the site card (#2663): what the record knows. Each is null when the source doesn't say.
    county: str | None = None
    status_as_of: str | None = None  # ISO date
    capacity_mw_planned: float | None = None
    capacity_mw_operational: float | None = None
    source_count: int | None = None
    coordinate_precision: str | None = None
    has_structure: bool = False


class SiteStructure(BaseModel):
    """One site's matched building outline (#2557, #2663, #2642): USA Structures (CC BY 4.0), else OpenStreetMap (ODbL)."""

    data_center_site_id: str
    match_method: str  # 'contains_point' | 'nearest_large' | 'nearest'
    distance_m: float | None = None
    square_feet: float | None = None
    height_m: float | None = None
    image_date: str | None = None
    footprint: dict  # GeoJSON geometry
    source_url: str | None = None
    license: str | None = None
    attribution: str | None = None


class SitePoints(BaseModel):
    state_code: str | None = None
    available: bool = False
    total: int = 0
    items: list[SitePoint] = []


_NEW_COLUMNS = ("source_count", "coordinate_precision", "address_approximate", "address_source")  # last two: #3482
_SCHEMA_TTL_S = 60.0
_schema_cache: dict[str, object] = {"at": 0.0, "cols": frozenset(), "structure": False, "footprint": False}


async def _schema_flags(conn) -> tuple[frozenset[str], bool, bool]:
    """Which newer data_center_site columns exist, and whether structure/footprint tables exist (cached for a minute).

    The live public view gets source_count / coordinate_precision on the next rebuild of data_center_site, so until then
    the query selects NULL for them instead of failing the whole layer.
    """
    now = time.monotonic()
    if now - float(_schema_cache["at"]) < _SCHEMA_TTL_S:
        return _schema_cache["cols"], bool(_schema_cache["structure"]), bool(_schema_cache["footprint"])  # type: ignore[return-value]
    rows = await conn.fetch(
        "SELECT a.attname FROM pg_attribute a WHERE a.attrelid = to_regclass('data_center_site') "
        "AND a.attname = ANY($1::text[]) AND NOT a.attisdropped",
        list(_NEW_COLUMNS),
    )
    cols = frozenset(r["attname"] for r in rows)
    structure = bool(await conn.fetchval("SELECT to_regclass('data_center_site_structure') IS NOT NULL"))
    footprint = bool(await conn.fetchval("SELECT to_regclass('data_center_site_footprint') IS NOT NULL"))
    _schema_cache.update(at=now, cols=cols, structure=structure, footprint=footprint)
    return cols, structure, footprint


def _points_sql(cols: frozenset[str], structure: bool, footprint: bool = False) -> str:
    """$1 state (or null)."""
    extra = ", ".join(f"s.{c}" if c in cols else f"NULL AS {c}" for c in _NEW_COLUMNS)
    exists_parts: list[str] = []
    if structure:
        exists_parts.append(
            "EXISTS (SELECT 1 FROM data_center_site_structure x WHERE x.data_center_site_id = s.data_center_site_id)"
        )
    if footprint:
        exists_parts.append(
            "EXISTS (SELECT 1 FROM data_center_site_footprint f WHERE f.data_center_site_id = s.data_center_site_id)"
        )
    if len(exists_parts) == 2:
        has = f"({exists_parts[0]} OR {exists_parts[1]})"
    elif len(exists_parts) == 1:
        has = exists_parts[0]
    else:
        has = "FALSE"
    return f"""
    SELECT s.data_center_site_id, s.site_name, s.status, s.latitude, s.longitude, s.operator, s.state_code,
           s.source_name, s.license, s.city, s.address, s.source_url,
           s.county, s.status_as_of, s.capacity_mw_planned, s.capacity_mw_operational, {extra},
           {has} AS has_structure
    FROM data_center_site s
    WHERE s.latitude IS NOT NULL AND s.longitude IS NOT NULL
      AND s.status IN ('operating', 'under_construction', 'planned')
      AND ($1::text IS NULL OR s.state_code = $1::text)
    ORDER BY s.state_code, s.site_name
"""


_STRUCTURE_SQL = """
    SELECT data_center_site_id, match_method, distance_m, square_feet, height_m, image_date, footprint_geojson,
           source_url, license, attribution
    FROM data_center_site_structure
    WHERE data_center_site_id = $1::text
"""

_FOOTPRINT_SQL = """
    SELECT data_center_site_id, match_method, match_meters AS distance_m,
           NULL::double precision AS square_feet, NULL::double precision AS height_m,
           NULL::date AS image_date, geometry_geojson AS footprint_geojson,
           source_url, license, attribution
    FROM data_center_site_footprint
    WHERE data_center_site_id = $1::text
"""


def _iso(v: object) -> str | None:
    if v is None:
        return None
    return v.isoformat() if isinstance(v, date) else str(v)


@router.get("/site-points", response_model=SitePoints)
async def data_center_site_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
) -> SitePoints:
    state_code = _state_code(state)
    with tracer.start_as_current_span("data-centers.site-points") as span:
        span.set_attribute("sites.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                cols, structure, footprint = await _schema_flags(conn)
                rows = await conn.fetch(_points_sql(cols, structure, footprint), state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("data center site points: relation not published yet ({})", e)
            return SitePoints(state_code=state_code)
        except Exception as exc:
            logger.exception("data center site points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Data center locations are unavailable right now.") from exc
        items = [
            SitePoint(
                id=str(r["data_center_site_id"]),
                name=r["site_name"] or "Data center site",
                status=r["status"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                operator=r["operator"],
                state_code=r["state_code"],
                source_name=r["source_name"],
                license=r["license"],
                city=r["city"],
                address=r["address"],
                address_approximate=r.get("address_approximate"),
                address_source=r.get("address_source"),
                source_url=r["source_url"],
                county=r["county"],
                status_as_of=_iso(r["status_as_of"]),
                capacity_mw_planned=r["capacity_mw_planned"],
                capacity_mw_operational=r["capacity_mw_operational"],
                source_count=r["source_count"],
                coordinate_precision=r["coordinate_precision"],
                has_structure=bool(r["has_structure"]),
            )
            for r in rows
        ]
        span.set_attribute("sites.points", len(items))
        return SitePoints(state_code=state_code, available=True, total=len(items), items=items)


@router.get("/sites/{data_center_site_id}/structure", response_model=SiteStructure)
async def data_center_site_structure(data_center_site_id: str) -> SiteStructure:
    """The building outline matched to one site (USA Structures, else OpenStreetMap); 404 when none."""
    with tracer.start_as_current_span("data-centers.site-structure"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    rows = await conn.fetch(_STRUCTURE_SQL, data_center_site_id)
                except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
                    rows = []
                if not rows:
                    try:
                        rows = await conn.fetch(_FOOTPRINT_SQL, data_center_site_id)
                    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
                        rows = []
        except Exception as exc:
            logger.exception("data center site structure failed")
            raise HTTPException(status_code=503, detail="The building outline is unavailable right now.") from exc
        if not rows:
            raise HTTPException(status_code=404, detail="No building outline for this site.")
        r = rows[0]
        try:
            footprint = json.loads(r["footprint_geojson"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=404, detail="No building outline for this site.") from None
        return SiteStructure(
            data_center_site_id=str(r["data_center_site_id"]),
            match_method=r["match_method"],
            distance_m=r["distance_m"],
            square_feet=r["square_feet"],
            height_m=r["height_m"],
            image_date=_iso(r["image_date"]),
            footprint=footprint,
            source_url=r["source_url"],
            license=r["license"],
            attribution=r["attribution"],
        )
