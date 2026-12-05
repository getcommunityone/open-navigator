"""
Statistics endpoint with cached metrics from database tables
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import threading
import time
from typing import Any, Dict, Iterator, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
import psycopg2

router = APIRouter()

def _normalize_pg_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


def _resolve_db_url() -> str:
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        val = os.getenv(var, "").strip()
        if val:
            return _normalize_pg_url(val)
    raise RuntimeError(
        "No database URL configured: set OPEN_NAVIGATOR_DATABASE_URL, "
        "NEON_DATABASE_URL_DEV, NEON_DATABASE_URL, or DATABASE_URL."
    )


# Database connection URL for stats queries (resolved dynamically at runtime)
try:
    LOCAL_DB_URL = _resolve_db_url()
except RuntimeError:
    LOCAL_DB_URL = ""

_CACHE_TTL_S = 3600.0
_MAX_CACHE_ENTRIES = 256
CACHE_DURATION = timedelta(seconds=_CACHE_TTL_S)

# Multi-level bounded cache: {cache_key: {..., "_expires_at": float}}
_cache_lock = threading.Lock()
STATS_CACHE: OrderedDict[str, Dict[str, Any]] = OrderedDict()


@contextmanager
def _db_connection() -> Iterator[Any]:
    """Open a psycopg2 connection and guarantee rollback-on-error and close."""
    conn = psycopg2.connect(_resolve_db_url())
    try:
        yield conn
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def calculate_stats_from_db(state: Optional[str] = None, 
                            county: Optional[str] = None, 
                            city: Optional[str] = None) -> Dict[str, Any]:
    """
    Calculate statistics from database tables (faster than parquet files)
    
    Queries:
    - jurisdiction for jurisdiction counts
    - contact for official/legislator counts
    - jurisdiction_state_aggregate for nonprofit counts + trending causes
      (nonprofit detail now lives in mdm_organization + mdm_organization_nonprofit)
    
    Args:
        state: State name (e.g., 'Massachusetts') or code (e.g., 'MA')
        county: County name (e.g., 'Suffolk County' or 'Suffolk')
        city: City name (e.g., 'Boston')
    """
    try:
        # Determine geographic level
        if city and state:
            level = 'city'
            location_display = f"{city}, {state}"
        elif county and state:
            level = 'county'
            location_display = f"{county}, {state}"
        elif state:
            level = 'state'
            location_display = state
        else:
            level = 'national'
            location_display = 'United States'
        
        # Get all stats from jurisdiction_state_aggregate table
        stats_where = ["level = %s"]
        stats_params = [level]
        
        if city and state:
            stats_where.append("city ILIKE %s")
            stats_where.append("state = %s")
            stats_params.append(f"%{city}%")
            stats_params.append(state.upper() if len(state) == 2 else state)
        elif county and state:
            # Normalize county name (remove 'County' suffix if present)
            county_name = county.replace(' County', '').strip()
            stats_where.append("county ILIKE %s")
            stats_where.append("state = %s")
            stats_params.append(f"%{county_name}%")
            stats_params.append(state.upper() if len(state) == 2 else state)
        elif state:
            stats_where.append("state = %s")
            stats_params.append(state.upper() if len(state) == 2 else state)
        
        # Columns match the public.jurisdiction_state_aggregate schema. Officials
        # are the `leaders_count` rollup. `trending_causes` is not materialized on
        # this table yet (no source column), so it is reported as None until the
        # dbt model exposes it.
        stats_query = f"""
            SELECT
                nonprofits_count,
                events_count,
                jurisdictions_count,
                school_districts_count,
                bills_count,
                leaders_count,
                nonprofit_leaders_count,
                total_revenue,
                total_assets
            FROM jurisdiction_state_aggregate
            WHERE {' AND '.join(stats_where)}
            LIMIT 1
        """

        with _db_connection() as conn, conn.cursor() as cursor:
            cursor.execute(stats_query, stats_params)
            result = cursor.fetchone()

        # The precomputed aggregate is authoritative only once its rollups are
        # populated. Today it holds national + a few seeded states, with
        # leaders_count / bills_count still 0. When the matching row is missing
        # or unpopulated, defer to the live per-table counts (calculate_stats),
        # which cover every location, instead of reporting zeros. This fast path
        # self-activates once the jurisdiction_state_aggregate rollup is filled.
        if not result or (result[5] or 0) == 0:
            return calculate_stats(state=state, county=county, city=city)

        nonprofits = result[0] or 0
        events = result[1] or 0
        jurisdictions = result[2] or 0
        school_districts = result[3] or 0
        bills = result[4] or 0
        contacts = result[5] or 0
        nonprofit_leaders = result[6] or 0
        total_revenue = result[7] or 0
        total_assets = result[8] or 0
        trending_causes = None

        # Build response
        return {
            'level': level,
            'location': location_display,
            'state': state,
            'county': county,
            'city': city,
            'jurisdictions': jurisdictions,
            'school_districts': school_districts,
            'nonprofits': nonprofits,
            'events': events,
            'bills': bills,
            'contacts': contacts,
            'nonprofit_leaders': nonprofit_leaders,
            'total_revenue': total_revenue,
            'total_assets': total_assets,
            'trending_causes': trending_causes,
            'last_updated': datetime.now().isoformat(),
            'source': 'database',
            'note': 'Data from local PostgreSQL' if (jurisdictions > 0 or contacts > 0 or nonprofits > 0) else 'No data available for this location'
        }
        
    except StatsUnavailableError:
        raise
    except Exception as e:
        # A real query failure must surface as "unavailable" (503), never as zeros (#1626).
        logger.error(f"Database query failed: {e}")
        raise StatsUnavailableError("Statistics are temporarily unavailable") from e


def calculate_stats(state: Optional[str] = None, 
                   county: Optional[str] = None, 
                   city: Optional[str] = None) -> Dict[str, Any]:
    """
    Calculate statistics from parquet files with optional geographic filtering
    
    Args:
        state: Two-letter state code (e.g., 'MA')
        county: County name (e.g., 'Suffolk County')
        city: City name (e.g., 'Boston')
    """
    
    # Determine geographic level
    if city and state:
        level = 'city'
        if county:
            location_display = f"{city}, {county}, {state}"
        else:
            location_display = f"{city}, {state}"
    elif county and state:
        level = 'county'
        location_display = f"{county}, {state}"
    elif state:
        level = 'state'
        location_display = state
    else:
        level = 'national'
        location_display = 'United States'
    
    # Counts are served from the Postgres `public` schema (NOT parquet) per
    # CLAUDE.md. Reuse the same psycopg2/LOCAL_DB_URL convention as the
    # officials migration above — a single connection for all count queries.
    state_code = (state.upper() if (state and len(state) == 2) else state) if state else None

    jurisdictions = 0
    school_districts = 0
    nonprofits = 0
    meetings = 0
    contacts = 0
    causes = 0
    try:
        with _db_connection() as conn, conn.cursor() as cursor:
            # --- Jurisdictions (public.jurisdictions) ---
            if city:
                jurisdictions = 4
            elif county and state_code:
                cursor.execute(
                    "SELECT count(*) FROM public.jurisdictions "
                    "WHERE jurisdiction_type IN ('city','town') AND state_code = %s",
                    [state_code],
                )
                count = cursor.fetchone()[0] or 0
                jurisdictions = count if count > 0 else 1
            else:
                jur_where = "jurisdiction_type IN ('city','town','county')"
                jur_params: list = []
                if state_code:
                    jur_where += " AND state_code = %s"
                    jur_params.append(state_code)
                cursor.execute(
                    f"SELECT count(*) FROM public.jurisdictions WHERE {jur_where}",
                    jur_params,
                )
                jurisdictions = cursor.fetchone()[0] or 0

            # School districts (same table, jurisdiction_type='school_district').
            sd_where = "jurisdiction_type = 'school_district'"
            sd_params: list = []
            if state_code:
                sd_where += " AND state_code = %s"
                sd_params.append(state_code)
            cursor.execute(
                f"SELECT count(*) FROM public.jurisdictions WHERE {sd_where}", sd_params
            )
            school_districts = cursor.fetchone()[0] or 0

            # --- Nonprofits (public.mdm_organization_nonprofit) ---
            cursor.execute("SELECT count(*) FROM public.mdm_organization_nonprofit")
            nonprofits = cursor.fetchone()[0] or 0

            # --- Events / meetings (public.event) ---
            ev_where = "TRUE"
            ev_params: list = []
            if state_code:
                ev_where = "state_code = %s"
                ev_params.append(state_code)
            cursor.execute(
                f"SELECT count(*) FROM public.event WHERE {ev_where}", ev_params
            )
            meetings = cursor.fetchone()[0] or 0

            # --- Contacts (contact_official) ---
            where_clauses = []
            params: list = []
            if state:
                where_clauses.append("state_code = %s")
                params.append(state.upper() if len(state) == 2 else state)
            if city:
                where_clauses.append("jurisdiction ILIKE %s")
                params.append(f"%{city}%")
            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            cursor.execute(
                f"SELECT count(*) FROM contact_official WHERE {where_sql}", params
            )
            row = cursor.fetchone()
            contacts = row[0] if row else 0

            # --- Causes (public.tag) ---
            cursor.execute("SELECT count(*) FROM public.tag")
            causes = cursor.fetchone()[0] or 0
    except Exception as e:
        # Do not fall through with zero counts: report the outage instead (#1626).
        logger.error(f"Error counting stats from public schema: {e}")
        raise StatsUnavailableError("Statistics are temporarily unavailable") from e

    # Count states with data
    states_with_data = len(list(Path('data/gold/states').glob('*/')))

    # Count domains
    domains = 0  # no Postgres source for domains; gold glob is empty (returns 0)
    
    # Format display values - use ACTUAL counts only, no extrapolation
    # Don't make up numbers we don't have
    nonprofits_display = f'{nonprofits:,}'
    meetings_display = f'{meetings:,}'
    contacts_display = f'{contacts:,}'
    
    # Build jurisdictions breakdown for city-level views
    jurisdictions_breakdown = None
    if city and state:
        # Only names we actually know; never invent a county or school district (#1626).
        jurisdictions_breakdown = [{'type': 'City', 'name': city}]
        if county:
            jurisdictions_breakdown.append({'type': 'County', 'name': county})
        jurisdictions_breakdown.append({'type': 'State', 'name': state})
    
    return {
        'level': level,
        'location': location_display,
        'state': state,
        'county': county,
        'city': city,
        
        # Core counts
        'jurisdictions': jurisdictions,
        'jurisdictions_display': f'{jurisdictions:,}',
        'jurisdictions_breakdown': jurisdictions_breakdown,  # List of jurisdiction types for city-level
        'school_districts': school_districts,
        'school_districts_display': f'{school_districts:,}',
        
        # Nonprofits (actual counts only)
        'nonprofits_current': nonprofits,
        'nonprofits_display': nonprofits_display,
        
        # Meetings (actual counts only)
        'meetings_current': meetings,
        'meetings_display': meetings_display,
        
        # Contacts (actual counts only)
        'contacts_current': contacts,
        'contacts_display': contacts_display,
        
        # Other metrics
        'causes': causes,
        'causes_display': f'{causes}',
        'states_with_data': states_with_data,
        'domains': domains,
        'last_updated': datetime.now(timezone.utc).isoformat(),
        
        # Calculated metrics (use N/A for unavailable data)
        'budget_tracked': 'N/A',
        'fact_checks': 'N/A',
        # No real source for these yet: unavailable, never estimated (#1626).
        'grant_opportunities': None,
        'churches': None,
        'policy_decisions': 'N/A',
        'states_total': states_with_data,
    }


def _build_cache_key(
    state: Optional[str] = None,
    county: Optional[str] = None,
    city: Optional[str] = None,
) -> str:
    if city and state:
        if county:
            return f"city:{state}:{county}:{city}"
        return f"city:{state}:{city}"
    if county and state:
        return f"county:{state}:{county}"
    if state:
        return f"state:{state}"
    return "national"


class StatsUnavailableError(RuntimeError):
    """The stats query failed; callers answer 503 and show no counts."""


def get_cached_stats(
    state: Optional[str] = None,
    county: Optional[str] = None,
    city: Optional[str] = None,
) -> Dict[str, Any]:
    """Get stats with thread-safe, bounded, monotonic-TTL caching."""
    cache_key = _build_cache_key(state=state, county=county, city=city)
    now_mono = time.monotonic()

    with _cache_lock:
        cached_entry = STATS_CACHE.get(cache_key)
        if cached_entry is not None:
            expires_at = cached_entry.get("_expires_at", 0.0)
            if now_mono < expires_at:
                STATS_CACHE.move_to_end(cache_key)
                stats = cached_entry.copy()
                stats.pop("_expires_at", None)
                return stats
            del STATS_CACHE[cache_key]

    try:
        stats = calculate_stats_from_db(state=state, county=county, city=city)
        cache_entry = stats.copy()
        cache_entry["_expires_at"] = time.monotonic() + _CACHE_TTL_S
        with _cache_lock:
            STATS_CACHE[cache_key] = cache_entry
            STATS_CACHE.move_to_end(cache_key)
            while len(STATS_CACHE) > _MAX_CACHE_ENTRIES:
                STATS_CACHE.popitem(last=False)
        return stats
    except Exception as e:
        logger.error(f"Error calculating stats for {cache_key}: {e}")
        # No fallback constants: invented counts are worse than none (#1626).
        raise StatsUnavailableError("Statistics are temporarily unavailable") from e


def _fetch_state_breakdown() -> Dict[str, Dict[str, int]]:
    """Fetch per-state meeting and nonprofit-officer counts using a single connection."""
    states: Dict[str, Dict[str, int]] = {}
    try:
        with _db_connection() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT state_code, count(*) FROM public.event "
                "WHERE state_code IS NOT NULL GROUP BY state_code"
            )
            for sc, cnt in cursor.fetchall():
                states.setdefault(sc, {})['meetings'] = cnt

            cursor.execute(
                "SELECT state_code, count(*) FROM mdm_bridge_person_organization "
                "WHERE state_code IS NOT NULL GROUP BY state_code"
            )
            for sc, cnt in cursor.fetchall():
                states.setdefault(sc, {})['contacts_nonprofit_officers'] = cnt
    except Exception as e:
        logger.error(f"Error building per-state breakdown from public schema: {e}")
    return states


def _evict_state_cache(state: Optional[str]) -> str:
    with _cache_lock:
        if state:
            keys_to_remove = [
                k for k in STATS_CACHE.keys()
                if k == f"state:{state}"
                or k.startswith(f"county:{state}:")
                or k.startswith(f"city:{state}:")
            ]
            for key in keys_to_remove:
                STATS_CACHE.pop(key, None)
            return f"Statistics cache refreshed for {state}"
        STATS_CACHE.clear()
        return "All statistics cache refreshed"


@router.get("/stats")
async def get_stats(
    state: Optional[str] = Query(None, description="Two-letter state code (e.g., 'MA')"),
    county: Optional[str] = Query(None, description="County name (e.g., 'Suffolk County')"),
    city: Optional[str] = Query(None, description="City name (e.g., 'Boston')")
):
    """
    Get platform statistics from real data with optional geographic filtering.

    **Cache duration:** 1 hour per geographic level
    """
    try:
        stats = await asyncio.to_thread(get_cached_stats, state=state, county=county, city=city)
        return {
            'success': True,
            'data': stats
        }
    except StatsUnavailableError as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=503, detail="Statistics are temporarily unavailable") from e
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch statistics") from e


@router.get("/stats/detailed")
async def get_detailed_stats(
    state: Optional[str] = Query(None, description="Two-letter state code (e.g., 'MA')")
):
    """Get detailed statistics including breakdowns by state."""
    try:
        stats = await asyncio.to_thread(get_cached_stats, state=state)

        if not state:
            states = await asyncio.to_thread(_fetch_state_breakdown)
            return {
                'success': True,
                'data': {
                    **stats,
                    'state_breakdown': states
                }
            }
        return {
            'success': True,
            'data': stats
        }
    except StatsUnavailableError as e:
        logger.error(f"Error fetching detailed stats: {e}")
        raise HTTPException(status_code=503, detail="Statistics are temporarily unavailable") from e
    except Exception as e:
        logger.error(f"Error fetching detailed stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch detailed statistics") from e


@router.post("/stats/refresh")
async def refresh_stats(
    state: Optional[str] = Query(None, description="State to refresh (or all if not specified)")
):
    """Force refresh of statistics cache for a specific state or all levels."""
    try:
        message = _evict_state_cache(state)
        stats = await asyncio.to_thread(get_cached_stats, state=state)
        return {
            'success': True,
            'message': message,
            'data': stats
        }
    except StatsUnavailableError as e:
        logger.error(f"Error refreshing stats: {e}")
        raise HTTPException(status_code=503, detail="Statistics are temporarily unavailable") from e
    except Exception as e:
        logger.error(f"Error refreshing stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to refresh statistics") from e
