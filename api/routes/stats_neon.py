"""
Statistics endpoint using Neon Postgres (fast!)
Replaces parquet file scanning with indexed database queries
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, Optional
from loguru import logger
import os
import asyncpg
from datetime import datetime, timedelta

from api.database import DATA_SEARCH_PATH

router = APIRouter()

# Cache for stats (TTL: 5 minutes - data in Neon changes infrequently)
STATS_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_DURATION = timedelta(minutes=5)

# Get database URL from environment
# Priority: OPEN_NAVIGATOR_DATABASE_URL > NEON_DATABASE_URL_DEV > NEON_DATABASE_URL > DATABASE_URL
NEON_DATABASE_URL_DEV = os.getenv('NEON_DATABASE_URL_DEV')
NEON_DATABASE_URL = os.getenv('NEON_DATABASE_URL')
OPEN_NAVIGATOR_DATABASE_URL = os.getenv('OPEN_NAVIGATOR_DATABASE_URL')
GENERIC_DATABASE_URL = os.getenv('DATABASE_URL')

DATABASE_URL = (
    (OPEN_NAVIGATOR_DATABASE_URL or '').strip()
    or (NEON_DATABASE_URL_DEV or '').strip()
    or (NEON_DATABASE_URL or '').strip()
    or (GENERIC_DATABASE_URL or '').strip()
    or None
)

# Connection pool (created on first request)
_db_pool = None

# Cached per-table column sets — invalid when pool resets; never cache empty (failed introspection).
_table_columns: Dict[str, frozenset] = {}

# When pg_catalog introspection fails (permissions, timing), use schema.sql shapes.
_TABLE_COLUMN_FALLBACKS: Dict[str, frozenset] = {
    "jurisdiction_state_aggregate": frozenset(
        {
            "state_code",
            "state",
            "level",
            "county",
            "city",
            "jurisdictions_count",
            "school_districts_count",
            "governments_count",
            "nonprofits_count",
            "events_count",
            "bills_count",
            "contacts_count",
            "nonprofit_leaders_count",
            "total_revenue",
            "total_assets",
            "trending_causes",
            "legislation_by_type",
            "organizations_by_type",
            "events_by_kind",
            "last_updated",
        }
    ),
    # public.civic_jurisdiction (migration 048): type→classification, state column is
    # ``state`` (no state_code), varchar PK ``id`` (old int PK is now ``legacy_id``).
    "civic_jurisdiction": frozenset(
        {
            "id",
            "legacy_id",
            "name",
            "classification",
            "state",
            "county",
            "geoid",
        }
    ),
    "contact": frozenset(
        {
            "id",
            "name",
            "state_code",
            "state",
            "city",
        }
    ),
    "contact_official": frozenset(
        {
            "id",
            "full_name",
            "title",
            "jurisdiction",
            "state_code",
            "state",
        }
    ),
}


def _reset_schema_cache() -> None:
    global _table_columns
    _table_columns = {}


async def _resolve_relation(conn, table: str) -> Optional[tuple[str, str]]:
    """Return (schema, relname) for first matching table/view/matview."""
    row = await conn.fetchrow(
        """
        SELECT n.nspname AS schema_name, c.relname AS rel_name
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r', 'v', 'm')
          AND c.relname = $1
          AND n.nspname NOT IN ('pg_catalog', 'information_schema')
        ORDER BY (n.nspname = 'public') DESC, n.nspname
        LIMIT 1
        """,
        table,
    )
    if not row:
        return None
    return row["schema_name"], row["rel_name"]


async def _get_table_columns(conn, table: str) -> frozenset:
    """Columns for ``table`` (lowercase names). Never caches empty sets."""
    if table in _table_columns:
        return _table_columns[table]

    cols: frozenset = frozenset()
    resolved = await _resolve_relation(conn, table)
    if resolved:
        schema, rel = resolved
        rows = await conn.fetch(
            """
            SELECT a.attname AS column_name
            FROM pg_catalog.pg_attribute a
            JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = $1
              AND c.relname = $2
              AND a.attnum > 0
              AND NOT a.attisdropped
            """,
            schema,
            rel,
        )
        cols = frozenset(str(r["column_name"]) for r in rows)

    if not cols:
        cols = _TABLE_COLUMN_FALLBACKS.get(table, frozenset())

    if cols:
        _table_columns[table] = cols
    return cols


def _state_usps_match_sql(columns: frozenset, param: str = "$1") -> str:
    """
    SQL boolean expression: row matches USPS state from API (2-letter in param).

    Supports:
    - dbt / schema.sql: state_code set, state often NULL
    - legacy migrate / calculate_stats_only: only `state` with 2-letter value
    - both columns present: match either code or 2-char state field
    """
    has_sc = "state_code" in columns
    has_st = "state" in columns
    if has_sc and has_st:
        return (
            f"(UPPER(TRIM(COALESCE(state_code::text, ''))) = UPPER(TRIM({param}::text)) "
            f"OR (state IS NOT NULL AND LENGTH(TRIM(state::text)) = 2 "
            f"AND UPPER(TRIM(state::text)) = UPPER(TRIM({param}::text)))"
            f")"
        )
    if has_sc:
        return f"UPPER(TRIM(COALESCE(state_code::text, ''))) = UPPER(TRIM({param}::text))"
    if has_st:
        return f"UPPER(TRIM(COALESCE(state::text, ''))) = UPPER(TRIM({param}::text))"
    raise ValueError(f"Table has neither state_code nor state among columns: {columns}")


async def _aggregate_table_exists(conn, table: str) -> bool:
    return (await _resolve_relation(conn, table)) is not None


async def _fetch_location_stats_from_jurisdiction(
    conn,
    *,
    state_val: str,
    county: Optional[str] = None,
    city: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Build minimal stats from ``public.civic_jurisdiction`` when aggregate table is missing."""
    jur_cols = await _get_table_columns(conn, "civic_jurisdiction")
    if not jur_cols:
        return None
    if not await _aggregate_table_exists(conn, "civic_jurisdiction"):
        return None

    jur_state_pred = _state_usps_match_sql(jur_cols, "$1")
    # ``jur_filter`` constrains the jurisdiction (city/county) count; ``school_filter``
    # narrows the school-district count to the same locality by name.
    jur_filter = ""
    school_filter = ""
    params: list[Any] = [state_val]
    if city:
        # civic_jurisdiction stores incorporated places with a trailing " city"
        # (e.g. "Tuscaloosa city"), alongside same-named "<X> County" (classification
        # 'county') and "<X> CCD" (classification 'township') rows. Without a
        # classification filter + anchored name match, a bare ``name ILIKE '%city%''``
        # summed all three -> inflated city count. Constrain to real cities and match
        # the city name with or without the stored " city" suffix (still case-insensitive).
        # Strip a user-supplied " city" suffix so both forms compare equally.
        city_name = city.strip()
        if city_name.lower().endswith(" city"):
            city_name = city_name[: -len(" city")].strip()
        params.append(city_name)
        params.append(f"{city_name} city")
        name_pred = f"(name ILIKE ${len(params) - 1} OR name ILIKE ${len(params)})"
        jur_filter = f" AND classification = 'city' AND {name_pred}"
        # School districts are not stored with a " city" suffix; match on the bare name.
        school_name_param = len(params) - 1  # the un-suffixed city name
        school_filter = f" AND name ILIKE ${school_name_param}"
    elif county:
        county_name = county.replace(" County", "").strip() if county else county
        params.append(f"%{county_name}%")
        jur_filter = (
            f" AND classification = 'county'"
            f" AND (name ILIKE ${len(params)} OR county ILIKE ${len(params)})"
        )
        school_filter = f" AND (name ILIKE ${len(params)} OR county ILIKE ${len(params)})"

    jurisdiction_query = f"""
        SELECT COUNT(DISTINCT id) AS count
        FROM civic_jurisdiction
        WHERE ({jur_state_pred}){jur_filter}
    """
    jur_result = await conn.fetchrow(jurisdiction_query, *params)
    jurisdictions = int(jur_result["count"] or 0) if jur_result else 0

    school_query = f"""
        SELECT COUNT(*) AS count
        FROM civic_jurisdiction
        WHERE classification = 'school_district'
          AND ({jur_state_pred}){school_filter}
    """
    school_result = await conn.fetchrow(school_query, *params)
    school_districts = int(school_result["count"] or 0) if school_result else 0

    # Leaders fallback = elected/government officials in this state
    # (contact_official). Persons is left at 0 here: a live count off the
    # 13.7M-row person index is ~2 min, so persons_count is served only from the
    # precomputed aggregate row. This helper only runs when no aggregate row
    # exists for the location.
    leaders = 0
    if await _aggregate_table_exists(conn, "contact_official"):
        official_cols = await _get_table_columns(conn, "contact_official")
        if official_cols:
            official_state_pred = _state_usps_match_sql(official_cols, "$1")
            official_result = await conn.fetchrow(
                f"SELECT COUNT(*) AS count FROM contact_official WHERE ({official_state_pred})",
                state_val,
            )
            leaders = int(official_result["count"] or 0) if official_result else 0

    if jurisdictions <= 0 and leaders <= 0:
        return None

    level = "city" if city else "county" if county else "state"
    return {
        "level": level,
        "state": state_val,
        "county": county,
        "city": city,
        "jurisdictions_count": jurisdictions,
        "school_districts_count": school_districts,
        "nonprofits_count": 0,
        "events_count": 0,
        "bills_count": 0,
        "persons_count": 0,
        "leaders_count": leaders,
        "total_revenue": 0,
        "total_assets": 0,
        "last_updated": datetime.now(),
        "source": "database",
    }


async def get_db_pool():
    """Get or create database connection pool"""
    global _db_pool
    if _db_pool is None:
        if not DATABASE_URL:
            raise ValueError(
                "DATABASE_URL not configured (set OPEN_NAVIGATOR_DATABASE_URL, NEON_DATABASE_URL_DEV, "
                "NEON_DATABASE_URL, or DATABASE_URL)"
            )

        if OPEN_NAVIGATOR_DATABASE_URL and DATABASE_URL == OPEN_NAVIGATOR_DATABASE_URL.strip():
            db_type = "OPEN_NAVIGATOR_DATABASE_URL"
        elif NEON_DATABASE_URL_DEV and DATABASE_URL == NEON_DATABASE_URL_DEV.strip():
            db_type = "Development (NEON_DATABASE_URL_DEV)"
        else:
            db_type = "Production/Neon (NEON_DATABASE_URL or DATABASE_URL)"
        logger.info(f"🗄️  [Stats] Connecting to {db_type}: {DATABASE_URL[:50]}...")
        
        _reset_schema_cache()
        _db_pool = await asyncpg.create_pool(
            DATABASE_URL, min_size=1, max_size=10,
            server_settings={"search_path": DATA_SEARCH_PATH},
        )
    return _db_pool


@router.get("/stats")
async def get_stats(
    state: Optional[str] = Query(None, description="Two-letter state code (e.g., MA)"),
    county: Optional[str] = Query(None, description="County name (e.g., Suffolk County)"),
    city: Optional[str] = Query(None, description="City name (e.g., Boston)")
):
    """
    Get statistics from Neon Postgres database
    
    **Performance**: ~10-50ms (vs 3-10 seconds with parquet files)
    
    - **National**: GET /api/stats
    - **State**: GET /api/stats?state=MA
    - **County**: GET /api/stats?state=MA&county=Suffolk%20County
    - **City**: GET /api/stats?state=MA&city=Boston
    
    Returns comprehensive statistics including:
    - Jurisdiction counts (cities, counties, school districts)
    - Nonprofit counts and financials
    - Event/meeting counts
    - Contact/officer counts
    """
    
    try:
        # Determine cache key and query parameters
        if city and state:
            cache_key = f"city:{state}:{city}"
            level = 'city'
            location_display = f"{city}, {state}"
        elif county and state:
            cache_key = f"county:{state}:{county}"
            level = 'county'
            location_display = f"{county}, {state}"
        elif state:
            cache_key = f"state:{state}"
            level = 'state'
            location_display = state
        else:
            cache_key = "national"
            level = 'national'
            location_display = 'United States'
        
        # Check cache
        if cache_key in STATS_CACHE:
            cached = STATS_CACHE[cache_key]
            if datetime.now() - cached['timestamp'] < CACHE_DURATION:
                logger.debug(f"🚀 Cache hit for {cache_key}")
                return cached['stats']
        
        # Query Neon database
        logger.info(f"📊 Fetching stats from Neon: {cache_key}")
        stats = await fetch_stats_from_neon(level, state, county, city)
        
        if not stats:
            # No data found - return empty stats
            stats = {
                'location': location_display,
                'level': level,
                'state': state,
                'county': county,
                'city': city,
                'jurisdictions': 0,
                'school_districts': 0,
                'governments': None,
                'nonprofits': 0,
                'events': 0,
                'bills': 0,
                'persons': 0,
                'leaders': 0,
                'nonprofit_leaders': 0,
                'decisions': 0,
                'total_revenue': 0,
                'total_assets': 0,
                'legislation_by_type': {},
                'organizations_by_type': {},
                'events_by_kind': {},
                'last_updated': None,
                'source': 'neon',
                'note': 'No data available for this location'
            }
        else:
            # Format response
            stats = {
                'location': location_display,
                'level': level,
                'state': state,
                'county': county,
                'city': city,
                'jurisdictions': stats.get('jurisdictions_count', 0),
                'school_districts': stats.get('school_districts_count', 0),
                # Local governments (#351): Census geographies minus statistical
                # areas (CDPs, CCDs). None — never a stand-in 0 — when the
                # serving table predates the column or the row is a fallback.
                'governments': stats.get('governments_count'),
                'nonprofits': stats.get('nonprofits_count', 0),
                'events': stats.get('events_count', 0),
                'bills': stats.get('bills_count', 0),
                # `persons` = everyone in the person index; `leaders` = elected/
                # government officials + nonprofit board members. (Replaces the
                # former single `contacts` metric — see migration 105.)
                'persons': stats.get('persons_count', 0),
                'leaders': stats.get('leaders_count', 0),
                # `nonprofit_leaders` = nonprofit LEADERSHIP POSITIONS (#291): one
                # per person-at-an-org (name + EIN), NOT distinct people — someone
                # on three boards counts three times, so it can exceed `persons`.
                # Label it "positions" wherever it is shown. Rollup
                # (added to public.jurisdiction_state_aggregate as
                # nonprofit_leaders_count). Distinct from `leaders`, which now
                # means civic/government officials only.
                'nonprofit_leaders': stats.get('nonprofit_leaders_count', 0),
                'decisions': stats.get('decisions_count', 0),
                'total_revenue': stats.get('total_revenue', 0),
                'total_assets': stats.get('total_assets', 0),
                'trending_causes': stats.get('trending_causes'),  # Include trending causes from dbt
                # Breakdown maps (#3404): kind -> positive integer; kinds with no rows are absent.
                # None when the serving table predates the column.
                'legislation_by_type': _clean_count_map(stats.get('legislation_by_type')),
                'organizations_by_type': _clean_count_map(stats.get('organizations_by_type')),
                'events_by_kind': _clean_count_map(stats.get('events_by_kind')),
                'last_updated': stats.get('last_updated'),
                'source': 'neon'
            }
        
        # Cache result
        STATS_CACHE[cache_key] = {
            'stats': stats,
            'timestamp': datetime.now()
        }
        
        return stats
        
    except Exception as e:
        logger.error(f"❌ Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


async def fetch_stats_from_neon(
    level: str,
    state: Optional[str] = None,
    county: Optional[str] = None,
    city: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Fetch statistics from Neon database
    
    Args:
        level: 'national', 'state', 'county', or 'city'
        state: State code (if applicable)
        county: County name (if applicable)
        city: City name (if applicable)
    
    Returns:
        Dictionary with stats or None if not found
    """
    try:
        pool = await get_db_pool()
        
        async with pool.acquire() as conn:
            stats_cols = await _get_table_columns(conn, "jurisdiction_state_aggregate")
            has_stats_table = await _aggregate_table_exists(conn, "jurisdiction_state_aggregate")
            if not stats_cols or not has_stats_table:
                logger.warning(
                    "jurisdiction_state_aggregate unavailable; querying jurisdiction directly"
                )
                if level in ("county", "city", "state") and state:
                    return await _fetch_location_stats_from_jurisdiction(
                        conn,
                        state_val=state.upper() if len(state) == 2 else state,
                        county=county,
                        city=city,
                    )
                return None

            state_pred_stats = _state_usps_match_sql(stats_cols, "$1")
            state_val = state.upper() if state and len(state) == 2 else state

            # Build query based on level
            if level == 'national':
                query = """
                    SELECT * FROM jurisdiction_state_aggregate 
                    WHERE level = 'national'
                    LIMIT 1
                """
                result = await conn.fetchrow(query)
                
            elif level == 'state':
                query = f"""
                    SELECT * FROM jurisdiction_state_aggregate 
                    WHERE level = 'state' AND ({state_pred_stats})
                    LIMIT 1
                """
                result = await conn.fetchrow(query, state_val)
                
            elif level == 'county':
                # Try county-level stats first
                # Normalize county name (remove 'County' suffix)
                county_name = county.replace(' County', '').strip() if county else county
                query = f"""
                    SELECT * FROM jurisdiction_state_aggregate 
                    WHERE level = 'county' 
                      AND ({state_pred_stats})
                      AND county ILIKE $2
                    LIMIT 1
                """
                result = await conn.fetchrow(query, state_val, f"%{county_name}%")
                
                # Fall back to state-level if county not found
                if not result and state:
                    logger.info(f"County '{county}' not found in stats, falling back to state '{state}'")
                    query = f"""
                        SELECT * FROM jurisdiction_state_aggregate 
                        WHERE level = 'state' AND ({state_pred_stats})
                        LIMIT 1
                    """
                    result = await conn.fetchrow(query, state_val)
                if not result and state:
                    return await _fetch_location_stats_from_jurisdiction(
                        conn,
                        state_val=state_val,
                        county=county,
                    )
                
            elif level == 'city':
                # Try city-level stats first from jurisdiction_state_aggregate
                query = f"""
                    SELECT * FROM jurisdiction_state_aggregate 
                    WHERE level = 'city' 
                      AND ({state_pred_stats})
                      AND city ILIKE $2
                    LIMIT 1
                """
                result = await conn.fetchrow(query, state_val, f"%{city}%")
                
                # If not in jurisdiction_state_aggregate, fall through to the
                # shared helper which counts directly off `jurisdiction` /
                # `contact` and is safe when those tables don't exist on Neon
                # (the helper returns None instead of raising).
                if not result:
                    logger.info(f"City '{city}' not in jurisdiction_state_aggregate, querying jurisdiction directly")
                    helper_result = await _fetch_location_stats_from_jurisdiction(
                        conn,
                        state_val=state_val,
                        city=city,
                    )
                    if helper_result is not None:
                        return helper_result
                
                # Still no data? Fall back to state-level
                if not result and state:
                    logger.info(f"City '{city}' not found in database, falling back to state '{state}'")
                    query = f"""
                        SELECT * FROM jurisdiction_state_aggregate 
                        WHERE level = 'state' AND ({state_pred_stats})
                        LIMIT 1
                    """
                    result = await conn.fetchrow(query, state_val)
            
            else:
                return None
            
            if result:
                # Parse JSONB fields if they exist
                import json
                result_dict = dict(result)
                for json_col in (
                    'trending_causes',
                    'legislation_by_type',
                    'organizations_by_type',
                    'events_by_kind',
                ):
                    if result_dict.get(json_col) and isinstance(result_dict[json_col], str):
                        result_dict[json_col] = json.loads(result_dict[json_col])
                return result_dict
            return None
            
    except Exception as e:
        logger.error(f"Database query error: {e}")
        raise


_REFERENCE_COUNTS_CACHE: Dict[str, Any] = {}


def _clean_count_map(value: Any) -> Optional[Dict[str, int]]:
    """Return a {kind: int} map with only positive counts, or None when absent.

    Kinds with no rows are omitted rather than serialized as stand-in 0s (#3404).
    """
    if value is None:
        return None
    if isinstance(value, str):
        import json
        value = json.loads(value)
    if not isinstance(value, dict):
        return None
    out: Dict[str, int] = {}
    for k, v in value.items():
        if v is None:
            continue
        try:
            iv = int(v)
        except (TypeError, ValueError):
            continue
        if iv > 0:
            out[str(k)] = iv
    return out


def _int_or_none(value: Any) -> Optional[int]:
    """Real integer count, or None when the column/row is missing."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


async def fetch_national_reference_counts() -> Dict[str, Any]:
    """National reference-data counts for ``GET /data/status``.

    - jurisdictions / school_districts / nonprofits / events / bills come from the
      same pre-aggregated national row ``GET /api/stats`` serves
      (``jurisdiction_state_aggregate`` WHERE level = 'national').
    - counties / municipalities are not in that row, so they come from one grouped
      count over ``civic_jurisdiction`` (~85k rows; classification 'county' / 'city').

    Every value is a real warehouse count or ``None`` when it can't be computed
    (missing relation/column/row or DB error) — never a stand-in number.
    ``last_updated`` is the aggregate row's timestamp as an ISO string, or None.
    Cached for ``CACHE_DURATION``.
    """
    cached = _REFERENCE_COUNTS_CACHE.get("national")
    if cached and datetime.now() - cached["timestamp"] < CACHE_DURATION:
        return cached["counts"]

    from api.telemetry import tracer

    counts: Dict[str, Any] = {
        "jurisdictions": None,
        "school_districts": None,
        "nonprofits": None,
        "events": None,
        "bills": None,
        "counties": None,
        "municipalities": None,
        "last_updated": None,
    }
    ok = True

    with tracer.start_as_current_span("data_status.national_aggregate"):
        try:
            row = await fetch_stats_from_neon("national")
        except Exception as e:
            logger.warning(f"data status: national aggregate unavailable: {e}")
            row, ok = None, False
        if row:
            counts["jurisdictions"] = _int_or_none(row.get("jurisdictions_count"))
            counts["school_districts"] = _int_or_none(row.get("school_districts_count"))
            counts["nonprofits"] = _int_or_none(row.get("nonprofits_count"))
            counts["events"] = _int_or_none(row.get("events_count"))
            counts["bills"] = _int_or_none(row.get("bills_count"))
            last_updated = row.get("last_updated")
            if last_updated is not None:
                counts["last_updated"] = (
                    last_updated.isoformat()
                    if hasattr(last_updated, "isoformat")
                    else str(last_updated)
                )

    with tracer.start_as_current_span("data_status.civic_jurisdiction_counts"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if await _aggregate_table_exists(conn, "civic_jurisdiction"):
                    rows = await conn.fetch(
                        """
                        SELECT classification, COUNT(*) AS count
                        FROM civic_jurisdiction
                        WHERE classification IN ('county', 'city')
                        GROUP BY classification
                        """
                    )
                    by_class = {r["classification"]: int(r["count"]) for r in rows}
                    counts["counties"] = by_class.get("county", 0)
                    counts["municipalities"] = by_class.get("city", 0)
        except Exception as e:
            logger.warning(f"data status: civic_jurisdiction counts unavailable: {e}")
            ok = False

    # Don't pin a DB-error result in the cache; retry on the next call.
    if ok:
        _REFERENCE_COUNTS_CACHE["national"] = {"counts": counts, "timestamp": datetime.now()}
    return counts


@router.get("/stats/search")
async def search_stats(
    query: str = Query(..., description="Search query"),
    limit: int = Query(10, ge=1, le=100, description="Max results")
):
    """
    Search for locations (cities, counties, states) with statistics
    
    Example: GET /api/stats/search?query=boston&limit=5
    
    Returns matching locations with their statistics
    """
    try:
        pool = await get_db_pool()
        
        async with pool.acquire() as conn:
            # Search across all geographic levels
            results = await conn.fetch("""
                SELECT 
                    level,
                    state,
                    county,
                    city,
                    jurisdictions_count,
                    nonprofits_count,
                    events_count,
                    total_revenue
                FROM jurisdiction_state_aggregate
                WHERE 
                    (city ILIKE $1 OR county ILIKE $1 OR state ILIKE $1)
                    AND level != 'national'
                ORDER BY 
                    CASE level
                        WHEN 'city' THEN 1
                        WHEN 'county' THEN 2
                        WHEN 'state' THEN 3
                    END,
                    nonprofits_count DESC
                LIMIT $2
            """, f"%{query}%", limit)
            
            return [{
                'level': row['level'],
                'location': format_location(row),
                'state': row['state'],
                'county': row['county'],
                'city': row['city'],
                'jurisdictions': row['jurisdictions_count'],
                'nonprofits': row['nonprofits_count'],
                'events': row['events_count'],
                'total_revenue': row['total_revenue']
            } for row in results]
            
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def format_location(row) -> str:
    """Format location string from database row"""
    if row['city']:
        if row['county']:
            return f"{row['city']}, {row['county']}, {row['state']}"
        return f"{row['city']}, {row['state']}"
    elif row['county']:
        return f"{row['county']}, {row['state']}"
    elif row['state']:
        return row['state']
    return 'Unknown'


@router.on_event("shutdown")
async def shutdown_db_pool():
    """Close database connection pool on shutdown"""
    global _db_pool
    if _db_pool:
        await _db_pool.close()
        _db_pool = None
    _reset_schema_cache()
