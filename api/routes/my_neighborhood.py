"""The neighborhood a signed-in reader follows (#4216, MAP-5.1), and what our records hold around its middle.

Routes (prefix ``/api/me/neighborhood``), sign-in required (401 without it), never cached:

* ``GET /api/me/neighborhood`` is the area the reader follows and what is near its middle, with no location shared again.
* ``PUT /api/me/neighborhood`` follows one Census block group, the ``block_group_geoid`` ``POST /api/near-home`` gave back.
* ``POST /api/me/neighborhood/stop`` stops following and clears the saved area.

Only the block group is saved, an area of about 600 to 3,000 people, and only when the reader asks. The request has no
field for an address. Logs and spans hold neither the user nor the area (``privacy-and-data-ethics.md``).
"""

from __future__ import annotations

import math
from typing import Any, get_args

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field

from api.auth import require_auth
from api.models import User
from api.routes.governing_body import Body
from api.routes.near_home import (
    LEFT_OUT_NEIGHBORHOOD,
    RADIUS_MILES,
    Kind,
    NearHome,
    collect_around,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/me/neighborhood", tags=["near-home"])
tracer = trace.get_tracer(__name__)

NO_STORE = "no-store"
UNAVAILABLE = "Your neighborhood can't be loaded right now."
#: A rural block group can cover hundreds of square miles. The search grows with the area, up to this.
MAX_RADIUS_MILES = 10.0

_AREA_SQL = """
SELECT b.latitude, b.longitude, b.area_sq_miles,
       g.jurisdiction_id AS gov_id, g.name AS gov_name, g.jurisdiction_type AS gov_type, g.geoid AS gov_geoid,
       g.state_code AS gov_state,
       c.jurisdiction_id AS county_id, c.name AS county_name, c.jurisdiction_type AS county_type, c.geoid AS county_geoid,
       c.state_code AS county_state
FROM census_block_group b
LEFT JOIN jurisdictions g ON g.jurisdiction_id = b.jurisdiction_id
LEFT JOIN jurisdictions c ON c.jurisdiction_id = b.county_jurisdiction_id
WHERE b.geoid = $1
"""


class FollowNeighborhood(BaseModel):
    """Extra fields are refused, so an address can't be sent here by mistake."""

    model_config = ConfigDict(extra="forbid")

    block_group_geoid: str = Field(..., pattern=r"^[0-9]{12}$", description="A Census block group id, 12 digits.")


class Neighborhood(BaseModel):
    following: bool
    block_group_geoid: str | None = Field(None, description="The saved Census block group. The only thing we keep.")
    near: NearHome | None = Field(
        None, description="What is near the middle of the area. Null on a save, and when the area isn't on record."
    )


def _unavailable(exc: Exception) -> HTTPException:
    # The class name only: the error's text can quote the user id or the area.
    logger.error("my neighborhood: {}", type(exc).__name__)
    return HTTPException(status_code=503, detail=UNAVAILABLE, headers={"Cache-Control": NO_STORE})


def radius_miles(area_sq_miles: float) -> float:
    """A mile, or the radius of a circle as big as the area when that is larger, to the next tenth, 10 miles at most."""
    same_size = math.ceil(math.sqrt(max(area_sq_miles, 0.0) / math.pi) * 10) / 10
    return min(max(RADIUS_MILES, same_size), MAX_RADIUS_MILES)


def _body(row: Any, prefix: str) -> Body | None:
    if row[f"{prefix}_id"] is None:
        return None
    return Body(
        jurisdiction_id=row[f"{prefix}_id"],
        name=row[f"{prefix}_name"],
        jurisdiction_type=row[f"{prefix}_type"],
        geoid=row[f"{prefix}_geoid"],
        state_code=row[f"{prefix}_state"],
    )


_VALID_KINDS: tuple[Kind, ...] = get_args(Kind)


def _parse_kinds(raw: str | None) -> list[Kind] | None:
    """Parse optional ``?kinds=``: None = all kinds, 'none' = empty list, else validated subset."""
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        raise HTTPException(status_code=422, detail="kinds must name at least one kind or 'none'.")
    if parts == ["none"]:
        return []
    invalid = [p for p in parts if p not in _VALID_KINDS]
    if invalid:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown kind(s): {', '.join(invalid)}. Valid: {', '.join(_VALID_KINDS)}, none.",
        )
    return [k for k in _VALID_KINDS if k in parts]


@router.get("", response_model=Neighborhood)
async def get_neighborhood(
    response: Response,
    kinds: str | None = Query(
        None,
        description="Optional comma-separated kinds to load (e.g. 'decision') or 'none' for area+governing only.",
    ),
    current_user: User = Depends(require_auth),
) -> Neighborhood:
    """The area the reader follows, with what our records hold around its middle."""
    response.headers["Cache-Control"] = NO_STORE
    chosen_kinds = _parse_kinds(kinds)
    with tracer.start_as_current_span("my-neighborhood.get") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                geoid = await conn.fetchval(
                    "SELECT block_group_geoid FROM user_neighborhood WHERE user_id = $1", current_user.user_id
                )
                area = await conn.fetchrow(_AREA_SQL, geoid) if geoid else None
        except (asyncpg.PostgresError, OSError, RuntimeError) as e:
            raise _unavailable(e) from None
        span.set_attribute("my_neighborhood.following", geoid is not None)
        if geoid is None:
            return Neighborhood(following=False)
        if area is None:
            return Neighborhood(following=True, block_group_geoid=geoid)
        miles = radius_miles(float(area["area_sq_miles"]))
        near = NearHome(
            matched=True,
            scope="neighborhood",
            radius_miles=miles,
            block_group_geoid=geoid,
            governing=_body(area, "gov"),
            county=_body(area, "county"),
            left_out=LEFT_OUT_NEIGHBORHOOD,
        )
        if chosen_kinds is None or chosen_kinds:
            await collect_around(near, float(area["latitude"]), float(area["longitude"]), miles, kinds=chosen_kinds)
        return Neighborhood(following=True, block_group_geoid=geoid, near=near)


@router.put("", response_model=Neighborhood)
async def follow_neighborhood(
    body: FollowNeighborhood, response: Response, current_user: User = Depends(require_auth)
) -> Neighborhood:
    """Follow one block group. A second save replaces the first: a reader follows one neighborhood."""
    response.headers["Cache-Control"] = NO_STORE
    with tracer.start_as_current_span("my-neighborhood.follow"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                known = await conn.fetchval("SELECT 1 FROM census_block_group WHERE geoid = $1", body.block_group_geoid)
                if known:
                    await conn.execute(
                        "INSERT INTO user_neighborhood (user_id, block_group_geoid, followed_at) VALUES ($1, $2, now()) "
                        "ON CONFLICT (user_id) DO UPDATE SET block_group_geoid = EXCLUDED.block_group_geoid, "
                        "followed_at = EXCLUDED.followed_at",
                        current_user.user_id,
                        body.block_group_geoid,
                    )
        except (asyncpg.PostgresError, OSError, RuntimeError) as e:
            raise _unavailable(e) from None
        if not known:
            raise HTTPException(
                status_code=404, detail="We don't have that area on record.", headers={"Cache-Control": NO_STORE}
            )
        return Neighborhood(following=True, block_group_geoid=body.block_group_geoid)


@router.post("/stop", response_model=Neighborhood)
async def stop_following(response: Response, current_user: User = Depends(require_auth)) -> Neighborhood:
    """Stop following. The saved area is cleared, so nothing about where the reader lives is left."""
    response.headers["Cache-Control"] = NO_STORE
    with tracer.start_as_current_span("my-neighborhood.stop"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE user_neighborhood SET block_group_geoid = NULL, followed_at = NULL WHERE user_id = $1",
                    current_user.user_id,
                )
        except (asyncpg.PostgresError, OSError, RuntimeError) as e:
            raise _unavailable(e) from None
        return Neighborhood(following=False)
