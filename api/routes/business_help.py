"""``GET /api/business-help/points?state=&kind=`` (#2837): SBA business help offices for the Jobs and workforce map.

Rows from ``public.business_help_office``: Small Business Development Centers (``sbdc``), SCORE chapters (``score``)
and Women's Business Centers (``wbc``), the U.S. Small Business Administration's resource partners. An office with no
point is never returned or counted. Only office-level fields are served: no counselor or staff names.

Until the table is published the endpoint answers 200 with ``available: false`` and no points, so the map shows an
explicit empty state rather than invented offices (CLAUDE.md "No Fabricated Data").
"""

from __future__ import annotations

from typing import Annotated, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/business-help", tags=["business-help"])
tracer = trace.get_tracer(__name__)

SOURCE_NAME = "U.S. Small Business Administration, resource partners"
SOURCE_URL = "https://www.sba.gov/local-assistance"

OfficeKind = Literal["sbdc", "score", "wbc"]
KIND_LABEL: dict[str, str] = {
    "sbdc": "Small Business Development Center",
    "score": "SCORE chapter",
    "wbc": "Women's Business Center",
}


class BusinessHelpPoint(BaseModel):
    office_id: str
    kind: OfficeKind
    name: str
    address: str | None = None
    state_code: str | None = None
    latitude: float
    longitude: float
    website_url: str | None = None
    # The page this office's row came from, for the map's citation.
    source_url: str | None = None


class BusinessHelpSource(BaseModel):
    name: str = SOURCE_NAME
    url: str = SOURCE_URL
    # The newest fetched_at among the rows served (ISO 8601), or None when nothing is served.
    fetched_at: str | None = None


class BusinessHelpPoints(BaseModel):
    state_code: str | None = None
    kind: OfficeKind | None = None
    available: bool = False
    total: int = 0
    # Offices served per kind; a kind with none is absent.
    by_kind: dict[str, int] = {}
    points: list[BusinessHelpPoint] = []
    source: BusinessHelpSource = BusinessHelpSource()


_SQL = """
    SELECT office_id, kind, name, address, state_code, latitude, longitude, website_url, source_url, fetched_at
    FROM business_help_office
    WHERE latitude IS NOT NULL AND longitude IS NOT NULL
      AND kind IN ('sbdc', 'score', 'wbc')
      AND ($1::text IS NULL OR state_code = $1::text)
      AND ($2::text IS NULL OR kind = $2::text)
    ORDER BY state_code, kind, name, office_id
"""


@router.get("/points", response_model=BusinessHelpPoints)
async def business_help_points(
    state: str | None = Query(None, description="Optional 2-letter state code."),
    kind: Annotated[OfficeKind | None, Query(description="Optional office kind: sbdc, score or wbc.")] = None,
) -> BusinessHelpPoints:
    """Every placed SBA business help office, lean, for the map's "Business help" layer (``?layer=business-help``)."""
    state_code = _state_code(state)
    with tracer.start_as_current_span("business-help.points") as span:
        span.set_attribute("business_help.state", state_code or "")
        span.set_attribute("business_help.kind", kind or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, state_code, kind)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("business help points: relation not published yet ({})", e)
            return BusinessHelpPoints(state_code=state_code, kind=kind)
        except Exception as exc:
            logger.exception("business help points failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Business help offices are unavailable right now.") from exc
        points = [
            BusinessHelpPoint(
                office_id=str(r["office_id"]),
                kind=r["kind"],
                name=r["name"] or KIND_LABEL[r["kind"]],
                address=r["address"],
                state_code=r["state_code"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                website_url=r["website_url"],
                source_url=r["source_url"],
            )
            for r in rows
        ]
        by_kind: dict[str, int] = {}
        for p in points:
            by_kind[p.kind] = by_kind.get(p.kind, 0) + 1
        dates = [r["fetched_at"] for r in rows if r["fetched_at"]]
        source = BusinessHelpSource(fetched_at=max(dates).isoformat() if dates else None)
        span.set_attribute("business_help.points", len(points))
        return BusinessHelpPoints(
            state_code=state_code,
            kind=kind,
            available=True,
            total=len(points),
            by_kind=by_kind,
            points=points,
            source=source,
        )
