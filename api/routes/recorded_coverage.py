"""How much of a place our meeting recordings cover (#1348): ``GET /api/coverage/recorded-meetings``.

A story's counts ("data centers came up in 10 meetings") are counts of *our recordings*. This endpoint says how many
local governments and recorded meetings sit behind them for the scope, from ``recorded_meeting_year`` (one row per
government per year), so the page can state its coverage next to the count. Every number is a real count; when the table
is missing the response says ``available: false`` and every count is null, never zero (CLAUDE.md, No Fabricated Data).

There is deliberately no "of N governments" denominator: the ``jurisdictions`` mart counts census places (census-
designated places included) as cities, so it is not a reliable count of local governments
(web_docs/docs/guides/data-stories.md, "Recording coverage").
"""

from __future__ import annotations

import time
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.data_centers import JobClaimScope, build_scope
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/coverage", tags=["coverage"])
tracer = trace.get_tracer(__name__)


GOVERNMENTS_TOP = 10


class RecordedGovernment(BaseModel):
    jurisdiction_id: str = Field(..., description="The government's id; its meetings page is /jurisdiction/{jurisdiction_id}/meetings.")
    name: str = Field(..., description="The government's name as in recorded_meeting_year.")
    meetings: int = Field(..., description="Recorded meetings of this government in scope, all years.")
    last_meeting_year: str | None = Field(None, description="Latest year with a recorded meeting, as a 4-digit string.")


class RecordedCoverageResponse(BaseModel):
    scope: JobClaimScope
    available: bool = Field(..., description="False when recorded_meeting_year can't be read: every count is null.")
    governments: int | None = Field(None, description="Local governments with at least one recorded meeting in scope.")
    meetings: int | None = Field(None, description="Recorded meetings in scope, all years.")
    states: int | None = Field(
        None,
        description="Distinct state codes those governments are in. This counts the District of Columbia as one when it "
        "is present (see includes_dc), so 51 means 50 states and DC.",
    )
    governments_top: list[RecordedGovernment] | None = Field(
        None,
        description="The governments behind `governments`, top 10 by recorded meetings (one row per government, #1916). "
        "Null when unavailable; `governments` stays the full count.",
    )
    includes_dc: bool | None = Field(
        None,
        description="True when 'DC' is one of the distinct state codes counted in `states`, so a page can say "
        "'N-1 states and DC'. Null when unavailable. Territories (PR, GU, VI, ...) are not separated out: none had "
        "recorded meetings when this was added (#1705).",
    )


def build_coverage_sql(scope: JobClaimScope) -> tuple[str, list[Any]]:
    """Governments, meetings and states in scope. A city matches like the story's other city filters: a substring of
    the government's name (so "Tuscaloosa" counts the city and the Tuscaloosa City School District)."""
    where: list[str] = []
    params: list[Any] = []
    if scope.state_code:
        params.append(scope.state_code)
        where.append(f"state_code = ${len(params)}")
        if scope.city:
            params.append(f"%{scope.city}%")
            where.append(f"jurisdiction_name ILIKE ${len(params)}")
    sql = (
        "SELECT count(DISTINCT jurisdiction_id)::int AS governments, coalesce(sum(recorded_meetings), 0)::int AS meetings, "
        "count(DISTINCT state_code)::int AS states, coalesce(bool_or(state_code = 'DC'), false) AS includes_dc FROM recorded_meeting_year "
        f"WHERE {' AND '.join(where) or 'TRUE'}"
    )
    return sql, params


def build_top_governments_sql(scope: JobClaimScope) -> tuple[str, list[Any]]:
    """The governments in scope, most recorded meetings first (the same scope filter as the counts)."""
    sql, params = build_coverage_sql(scope)
    where = sql.split(" WHERE ", 1)[1]
    sql_top = (
        "SELECT jurisdiction_id, max(jurisdiction_name) AS name, sum(recorded_meetings)::int AS meetings, "
        "max(meeting_year)::text AS last_meeting_year FROM recorded_meeting_year "
        f"WHERE jurisdiction_id IS NOT NULL AND {where} GROUP BY jurisdiction_id "
        f"ORDER BY meetings DESC, name LIMIT {GOVERNMENTS_TOP}"
    )
    return sql_top, params


@router.get("/recorded-meetings", response_model=RecordedCoverageResponse)
async def recorded_meetings_coverage(
    state: str | None = Query(None, description="2-letter state code (a full name is normalized)."),
    city: str | None = Query(None, description="City or government name within the state."),
) -> RecordedCoverageResponse:
    """
    The local governments and recorded meetings behind a story's counts for the scope.

    Example:
        GET /api/coverage/recorded-meetings?state=FL
    """
    raw = build_scope(state, city, None)
    scope = JobClaimScope(
        level="city" if raw.state_code and raw.city else "state" if raw.state_code else "national",
        state_code=raw.state_code,
        state=raw.state,
        city=raw.city if raw.state_code else None,
    )
    sql, params = build_coverage_sql(scope)
    with tracer.start_as_current_span("coverage.recorded-meetings") as span:
        span.set_attribute("coverage.scope_level", scope.level)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(sql, *params)
                top_sql, top_params = build_top_governments_sql(scope)
                top_rows = await conn.fetch(top_sql, *top_params)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("coverage.relation_missing", True)
            logger.warning("coverage: 'recorded_meeting_year' isn't here yet ({}); unavailable", e)
            return RecordedCoverageResponse(scope=scope, available=False)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("coverage error (scope={}): {}", scope.model_dump(), e)
            raise HTTPException(status_code=500, detail="Failed to load recording coverage")
        return RecordedCoverageResponse(
            scope=scope,
            available=True,
            governments=row["governments"] if row else None,
            meetings=row["meetings"] if row else None,
            states=row["states"] if row else None,
            includes_dc=bool(row["includes_dc"]) if row else None,
            governments_top=[RecordedGovernment(**dict(r)) for r in top_rows if r["name"]] if row else None,
        )


class RecordedCoverageState(BaseModel):
    state_code: str = Field(..., description="2-letter state code (DC included).")
    governments: int = Field(..., description="Local governments with at least one recorded meeting in the state.")
    meetings: int = Field(..., description="Recorded meetings in the state, all years.")


class RecordedCoverageByStateResponse(BaseModel):
    available: bool = Field(..., description="False when recorded_meeting_year can't be read: `states` is empty.")
    states: list[RecordedCoverageState] = Field(
        default_factory=list,
        description="One row per state with at least one recorded meeting. A state absent here has none recorded; when "
        "`available` is false nothing is known and a page must not read absence as none.",
    )


BY_STATE_SQL = (
    "SELECT state_code, count(DISTINCT jurisdiction_id)::int AS governments, "
    "coalesce(sum(recorded_meetings), 0)::int AS meetings FROM recorded_meeting_year "
    "WHERE state_code IS NOT NULL GROUP BY state_code HAVING coalesce(sum(recorded_meetings), 0) > 0 ORDER BY state_code"
)
"""Recorded coverage per state (#1693), so the maps can tell a state we record from one we have no recordings from in
one request instead of one per state."""


@router.get("/recorded-meetings/by-state", response_model=RecordedCoverageByStateResponse)
async def recorded_meetings_by_state() -> RecordedCoverageByStateResponse:
    """
    Local governments and recorded meetings per state, for the story maps' "we record meetings here" vs "no recordings
    from here yet" key (#1693).

    Example:
        GET /api/coverage/recorded-meetings/by-state
    """
    with tracer.start_as_current_span("coverage.recorded-meetings.by-state") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(BY_STATE_SQL)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("coverage.relation_missing", True)
            logger.warning("coverage by state: 'recorded_meeting_year' isn't here yet ({}); unavailable", e)
            return RecordedCoverageByStateResponse(available=False)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("coverage by state error: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load recording coverage by state")
        span.set_attribute("coverage.states", len(rows))
        return RecordedCoverageByStateResponse(
            available=True, states=[RecordedCoverageState(**dict(r)) for r in rows]
        )


class RecordedCoverageCounty(BaseModel):
    county_geoid: str = Field(..., description="The county's 5-digit FIPS code; the county map's feature id.")
    county: str | None = Field(None, description="County name, as in jurisdictions.")
    governments: int = Field(..., description="Local governments in the county (itself included) with a recorded meeting.")
    meetings: int = Field(..., description="Recorded meetings of those governments, all years.")


class RecordedCoverageByCountyResponse(BaseModel):
    state_code: str = Field(..., description="The state asked for (2-letter code).")
    available: bool = Field(..., description="False when recorded_meeting_county can't be read: `counties` is empty.")
    counties: list[RecordedCoverageCounty] = Field(
        default_factory=list,
        description="One row per county with at least one recorded meeting. A county absent here has none recorded; when "
        "`available` is false nothing is known and a page must not read absence as none. A city in two counties counts "
        "in both, so the counties can sum to more than the state's total.",
    )


BY_COUNTY_SQL = (
    "SELECT county_geoid, county, governments, meetings FROM recorded_meeting_county "
    "WHERE state_code = $1 AND meetings > 0 ORDER BY county_geoid"
)
"""Recorded coverage per county in one state (#1918), from recorded_meeting_county (one row per county_geoid)."""


@router.get("/recorded-meetings/by-county", response_model=RecordedCoverageByCountyResponse)
async def recorded_meetings_by_county(
    state: str = Query(..., description="2-letter state code, e.g. VA."),
) -> RecordedCoverageByCountyResponse:
    """
    Local governments and recorded meetings per county in a state, for the county map's "we record meetings here, this
    didn't come up" vs "no recordings from here yet" key (#1918, following #1693 on the state maps).

    Example:
        GET /api/coverage/recorded-meetings/by-county?state=VA
    """
    code = (state or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        raise HTTPException(status_code=400, detail="state must be a 2-letter state code.")
    with tracer.start_as_current_span("coverage.recorded-meetings.by-county") as span:
        span.set_attribute("coverage.state", code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(BY_COUNTY_SQL, code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("coverage.relation_missing", True)
            logger.warning("coverage by county: 'recorded_meeting_county' isn't here yet ({}); unavailable", e)
            return RecordedCoverageByCountyResponse(state_code=code, available=False)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("coverage by county error: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load recording coverage by county")
        span.set_attribute("coverage.counties", len(rows))
        return RecordedCoverageByCountyResponse(
            state_code=code, available=True, counties=[RecordedCoverageCounty(**dict(r)) for r in rows]
        )


class KindTotal(BaseModel):
    kind: str = Field(..., description="`city`, `town`, `county` or `school_district` (jurisdictions.jurisdiction_type).")
    governments: int = Field(..., description="Governments of this kind with at least one meeting on record.")


class RecordTotalsResponse(BaseModel):
    available: bool = Field(..., description="False when none of the figures could be read.")
    governments: int | None = Field(
        None,
        description="Local governments with at least one meeting on record: an agenda, minutes, a video or a transcript. "
        "The sum of `governments_by_kind`. Larger than recorded-meetings' `governments`, which needs a transcript.",
    )
    governments_by_kind: list[KindTotal] = Field(default_factory=list, description="The same governments by kind, most first.")
    meetings: int | None = Field(
        None, description="Meetings we hold a transcript of, all years: the same figure as recorded-meetings' `meetings`."
    )
    officials: int | None = Field(
        None, description="People now holding a local office on record (government, school board and county offices)."
    )


GOVERNMENTS_BY_KIND_SQL = (
    "SELECT j.jurisdiction_type AS kind, count(*)::int AS governments FROM jurisdictions j "
    "WHERE j.jurisdiction_type IN ('city', 'town', 'county', 'school_district') "
    "AND (EXISTS (SELECT 1 FROM meeting_source_map m WHERE m.jurisdiction_id = j.jurisdiction_id) "
    "OR EXISTS (SELECT 1 FROM place_platform_meeting p WHERE p.jurisdiction_id = j.jurisdiction_id)) "
    "GROUP BY 1 ORDER BY 2 DESC, 1"
)
"""Governments we hold a meeting of (#5815). A place counts once, however many meetings or sources it has."""

LOCAL_OFFICIALS_SQL = (
    "SELECT count(DISTINCT p.person_id)::int AS officials FROM person_government p "
    "LEFT JOIN jurisdictions j ON j.jurisdiction_id = p.jurisdiction_id "
    "WHERE p.is_current AND p.office IN ('government', 'school_board', 'county') "
    "AND coalesce(j.jurisdiction_category, '') <> 'state'"
)
"""Current local officials (#5815), by the rule of ``coverage_daily``'s ``officials_local``."""

TOTALS_TTL_S = 3600
_totals_cache: tuple[float, RecordTotalsResponse] | None = None


async def _rows_or_none(conn: Any, sql: str, *params: Any) -> list[Any] | None:
    """The rows, or None when a table or column isn't in this database yet: that figure is then unknown, not zero."""
    try:
        return await conn.fetch(sql, *params)
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("record totals: a table isn't here yet ({}); that figure is left out", e)
        return None


@router.get("/totals", response_model=RecordTotalsResponse)
async def record_totals() -> RecordTotalsResponse:
    """
    How much is on record nationwide: local governments, meetings and local officials, for the top of the Places page and
    of Home (#5815). Each figure is null, never zero, when it can't be read. Kept for an hour.

    Example:
        GET /api/coverage/totals
    """
    global _totals_cache
    if _totals_cache and time.monotonic() - _totals_cache[0] < TOTALS_TTL_S:
        return _totals_cache[1]
    with tracer.start_as_current_span("coverage.totals") as span:
        try:
            meetings_sql, params = build_coverage_sql(JobClaimScope(level="national"))
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                kinds = await _rows_or_none(conn, GOVERNMENTS_BY_KIND_SQL)
                recorded = await _rows_or_none(conn, meetings_sql, *params)
                people = await _rows_or_none(conn, LOCAL_OFFICIALS_SQL)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("record totals error: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load record totals")
        by_kind = [KindTotal(**dict(r)) for r in kinds or []]
        out = RecordTotalsResponse(
            available=False,
            governments=sum(k.governments for k in by_kind) or None,
            governments_by_kind=by_kind,
            meetings=(recorded[0]["meetings"] or None) if recorded else None,
            officials=(people[0]["officials"] or None) if people else None,
        )
        out.available = any(v is not None for v in (out.governments, out.meetings, out.officials))
        # A partial answer isn't kept, so a table that arrives later shows at once.
        if None not in (out.governments, out.meetings, out.officials):
            _totals_cache = (time.monotonic(), out)
        return out
