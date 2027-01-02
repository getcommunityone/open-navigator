"""
Unified Search API
LinkedIn-style search across leaders, persons, meetings, organizations, and causes
Uses hybrid approach: PostgreSQL (primary, fast) + HuggingFace Search API + DuckDB (fallback)
"""
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any

from api.routes.meeting_browse import BodyType
from pathlib import Path
import asyncio
import contextvars
import json
from loguru import logger
import re
import os
import sys
import asyncpg
import requests
from functools import lru_cache
from datetime import date, datetime, timedelta

from api.errors import ErrorDetail, parse_error
from api.telemetry import tracer
from api import search_cache
from opentelemetry.trace import SpanKind

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.utils.calendar_year_util import calendar_year_label

# Import PostgreSQL search functions (primary)
from api.routes import search_help_events, search_postgres
from api.privacy_redaction import ensure_officials, hide_same_addresses, redact_text
from api.routes.zip_lookup import zip_place_ids
from api.zip_lookup import normalize_zip
from core_lib.privacy import is_school_board

# Import HuggingFace Search helpers
# (search_contacts_hf removed: officials now come from contact_official via
# search_postgres.search_officials_pg, not the HF/parquet officials feed.)
from api.routes.hf_search import (
    search_organizations_hf,
    search_jurisdictions_hf,
    is_dataset_indexed
)

router = APIRouter(tags=["search"])

# Per-type sub-search timeout (seconds). The unified search fans every requested
# type out concurrently (asyncio.gather), so the combined response is only as fast
# as its SLOWEST type. Every well-indexed type returns sub-second; a pathological
# one (e.g. an un-capped ILIKE over public.grant) can take ~20s and, with no
# ceiling, drags the whole homepage past the frontend's fetch-abort window so NO
# category renders. Cap each sub-search: a slow type degrades to empty results for
# that type (the dispatcher already treats a per-type failure as empty via
# return_exceptions=True) instead of sinking the fast types. Override with
# SEARCH_SUBSEARCH_TIMEOUT_S.
#
# Value: a BACKSTOP, not a tuning knob. The legitimately heaviest types (orgs FTS,
# persons over mdm_person) run ~5-6s on a broad term, so the cap sits above them
# to avoid clipping real results to empty; it exists to kill true pathologies
# (the old ~19s un-indexed grants leg) well under the frontend's 20s fetch-abort.
SUBSEARCH_TIMEOUT_S = float(os.getenv("SEARCH_SUBSEARCH_TIMEOUT_S", "10.0"))


def _format_exc(exc: BaseException, *, timeout_s: float | None = None) -> str:
    """Format an exception with its class name so blank messages (e.g. TimeoutError) never log empty (#2124)."""
    msg = str(exc).strip()
    name = type(exc).__name__
    if msg:
        return f"{name}: {msg}"
    if isinstance(exc, TimeoutError) and timeout_s is not None:
        return f"{name} (exceeded {timeout_s}s)"
    return name

# Detect deployment environment
IS_HF_SPACES = os.getenv("HF_SPACES") == "1"
HF_ORGANIZATION = os.getenv('HF_ORGANIZATION', 'CommunityOne')

# Cache for count queries (TTL: 1 hour)
_count_cache = {}
_count_cache_ttl = {}

# Upper bound for the persons pager total. count_persons over mdm_person (~13.8M)
# with a city filter that fans out to tens of thousands of bridge rows is too
# expensive to count exactly for an honest total nobody pages through. We stop
# counting at the cap; a returned value == PERSON_COUNT_CAP means "this many or
# more" (the UI can render it as "1000+"). 1000 / 20-per-page = 50 pages, far
# past any real browse depth.
PERSON_COUNT_CAP = 1000

# Upper bound for the grants pager total. public.grant is ~6.7M rows with no
# full-text index, so even a location-scoped count is capped via a LIMIT subquery
# so a large state can't run long; a returned value == GRANT_COUNT_CAP means
# "this many or more". 5000 / 20-per-page = 250 pages, far past any real browse.
GRANT_COUNT_CAP = 5000

# Scope cut (Neon free-tier storage): the "persons" category serves
# mdm_person (~13.8M rows) plus its bridges and 990 compensation records —
# ~38 GB and almost entirely NON-government people (nonprofit officers, residents).
# Government leaders are served separately by the "leaders" category
# (contact_official). With this flag False, "persons" is stripped from
# every search so mdm_person / mdm_bridge_person_* / organization_nonprofit_compensation
# never get queried — and therefore don't need to be mirrored to Neon. Flip to
# True to restore full people search once storage allows.
PERSONS_SEARCH_ENABLED = False

# Search types backed by tables that may be absent from a serving database
# (for example NON_SERVING on Lakebase / Neon, #4330). Checked via one cached
# to_regclass catalog lookup before dispatching sub-searches so missing tables
# report unserved_types instead of silently returning 0 results.
TYPE_REQUIRED_TABLES: Dict[str, tuple[str, ...]] = {
    'organizations': ('public.mdm_organization', 'public.mdm_organization_nonprofit'),
    'grants': ('public."grant"',),
    'public_help': ('public.homeless_resource',),
    'events': ('public.local_event',),
}
TABLE_PRESENCE_TTL_S = 60.0
_table_presence_cache: Dict[str, tuple[datetime, bool]] = {}


async def _find_unserved_types(requested_types: List[str]) -> set[str]:
    """Return requested types whose required serving tables are missing (#4330).

    Uses a single ``to_regclass`` query with a short TTL cache so a newly
    published table is picked up within a minute. Fails open (returns no
    unserved types and skips caching) if the database pool cannot be reached.
    """
    needed_types = [t for t in requested_types if t in TYPE_REQUIRED_TABLES]
    if not needed_types:
        return set()

    needed_tables = sorted({tbl for t in needed_types for tbl in TYPE_REQUIRED_TABLES[t]})
    now = datetime.now()
    presence: Dict[str, bool] = {}
    to_check: List[str] = []
    for tbl in needed_tables:
        cached = _table_presence_cache.get(tbl)
        if cached and (now - cached[0]).total_seconds() < TABLE_PRESENCE_TTL_S:
            presence[tbl] = cached[1]
        else:
            to_check.append(tbl)

    if to_check:
        try:
            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT t, to_regclass(t) IS NOT NULL FROM unnest($1::text[]) AS t",
                    to_check,
                )
            for row in rows:
                exists = bool(row[1])
                presence[row[0]] = exists
                _table_presence_cache[row[0]] = (now, exists)
        except Exception as e:
            logger.warning(f"Skipping unserved-type table check: {_format_exc(e)}")
            return set()

    return {
        t
        for t in needed_types
        if any(presence.get(tbl) is False for tbl in TYPE_REQUIRED_TABLES[t])
    }

# Every.org API config (fallback only)
EVERYORG_API_KEY = os.getenv('EVERYORG_API_KEY', '')
EVERYORG_API_BASE = "https://partners.every.org/v0.2"


def get_hf_dataset_url(dataset_name: str) -> str:
    """
    Convert dataset name to HuggingFace parquet URL.
    
    HuggingFace Datasets library stores parquet files in the standard format:
    data/train-00000-of-00001.parquet
    
    Examples:
        states-ma-contacts-local-officials -> 
            https://huggingface.co/datasets/CommunityOne/states-ma-contacts-local-officials/resolve/main/data/train-00000-of-00001.parquet
    """
    return f"https://huggingface.co/datasets/{HF_ORGANIZATION}/{dataset_name}/resolve/main/data/train-00000-of-00001.parquet"


@lru_cache(maxsize=5000)
def fetch_form990_data(ein: str) -> Optional[Dict[str, Any]]:
    """
    Fetch enrichment data from ProPublica Nonprofit Explorer (FREE!)
    Uses their API to get website and mission from Form 990 filings
    """
    if not ein:
        return None
    
    try:
        clean_ein = str(ein).replace('-', '').zfill(9)
        url = f"https://projects.propublica.org/nonprofits/api/v2/organizations/{clean_ein}.json"
        
        response = requests.get(url, timeout=3)
        
        if response.status_code == 200:
            data = response.json()
            org = data.get('organization', {})
            filings = data.get('filings_with_data', [])
            
            # Get most recent filing data
            website = None
            mission = None
            
            if filings:
                # ProPublica provides website from most recent filing
                latest = filings[0]
                # Note: ProPublica API doesn't directly expose website field
                # but we can use their organization name and data as fallback
                pass
            
            return {
                'website': website,  # ProPublica doesn't expose this in API
                'mission': None,  # Would need to parse PDF
                'source': 'propublica',
                'last_updated': datetime.now().isoformat(),
                'tax_year': calendar_year_label(filings[0].get('tax_prd_yr')) if filings else None
            }
    except Exception as e:
        logger.debug(f"ProPublica lookup failed for EIN {ein}: {e}")
    
    return None


@lru_cache(maxsize=5000)
def fetch_everyorg_data(ein: str) -> Optional[Dict[str, Any]]:
    """Fetch enrichment data from Every.org API (cached) - FALLBACK ONLY"""
    if not EVERYORG_API_KEY or not ein:
        return None
    
    try:
        # Format EIN (remove dashes, ensure 9 digits)
        clean_ein = str(ein).replace('-', '').zfill(9)
        
        url = f"{EVERYORG_API_BASE}/nonprofit/{clean_ein}"
        headers = {
            "Authorization": f"Bearer {EVERYORG_API_KEY}",
            "Accept": "application/json"
        }
        
        response = requests.get(url, headers=headers, timeout=3)
        
        if response.status_code == 200:
            data = response.json()
            if data and 'data' in data and 'nonprofit' in data['data']:
                nonprofit = data['data']['nonprofit']
                tags = data['data'].get('nonprofitTags', [])
                causes = [tag.get('tagName') for tag in tags if tag.get('tagName')]
                
                return {
                    'mission': nonprofit.get('description') or nonprofit.get('descriptionLong'),
                    'website': nonprofit.get('websiteUrl'),
                    'logo_url': nonprofit.get('logoUrl'),
                    'profile_url': nonprofit.get('profileUrl'),
                    'causes': causes[:5],  # Limit to top 5 causes
                    'source': 'everyorg',
                    'last_updated': datetime.now().isoformat()
                }
    except Exception as e:
        logger.debug(f"Every.org lookup failed for EIN {ein}: {e}")
    
    return None


def get_enrichment_data(ein: str, existing_data: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Get enrichment data with intelligent backfill strategy
    
    Priority:
    1. Existing form_990_* data (if recent)
    2. GivingTuesday 990 XML (future: direct S3 access)
    3. ProPublica API (current fallback)
    4. Every.org API (last resort)
    
    Tracks source and update time for incremental processing
    """
    result = {
        'website': None,
        'mission': None,
        'logo_url': None,
        'profile_url': None,
        'causes': [],
        'data_sources': []
    }
    
    # Check existing data first (skip if older than 30 days)
    if existing_data:
        cutoff_date = datetime.now() - timedelta(days=30)
        
        # Check enrichment data (from any source: form_990, bigquery, etc.)
        if existing_data.get('enrichment_website'):
            last_updated = existing_data.get('enrichment_last_updated')
            if not last_updated or (isinstance(last_updated, str) and datetime.fromisoformat(last_updated) > cutoff_date):
                result['website'] = existing_data['enrichment_website']
                result['data_sources'].append('cached')
        
        if existing_data.get('enrichment_mission'):
            result['mission'] = existing_data['enrichment_mission']
            if 'cached' not in result['data_sources']:
                result['data_sources'].append('cached')
    
    # Try Every.org for missing fields (keeps logo and causes which 990 doesn't have)
    if not result['website'] or not result['mission']:
        everyorg_data = fetch_everyorg_data(ein)
        if everyorg_data:
            if not result['website'] and everyorg_data.get('website'):
                result['website'] = everyorg_data['website']
                result['data_sources'].append('everyorg')
            
            if not result['mission'] and everyorg_data.get('mission'):
                result['mission'] = everyorg_data['mission']
                result['data_sources'].append('everyorg')
            
            # Always get logo and causes from Every.org
            result['logo_url'] = everyorg_data.get('logo_url')
            result['profile_url'] = everyorg_data.get('profile_url')
            result['causes'] = everyorg_data.get('causes', [])
            if result['logo_url'] or result['causes']:
                if 'everyorg' not in result['data_sources']:
                    result['data_sources'].append('everyorg')
    
    return result

class SearchResult:
    """Unified search result"""
    
    def __init__(self, 
                 result_type: str,
                 title: str,
                 subtitle: str,
                 description: str,
                 url: str,
                 score: float,
                 metadata: Dict[str, Any]):
        self.result_type = result_type
        self.title = title
        self.subtitle = subtitle
        self.description = description
        self.url = url
        self.score = score
        self.metadata = metadata
    
    def to_dict(self):
        return {
            "type": self.result_type,
            "title": self.title,
            "subtitle": self.subtitle,
            "description": self.description,
            "url": self.url,
            "score": self.score,
            "metadata": self.metadata
        }


# Result types whose title/description quote meeting text (transcript snippets, AI summaries, decision statements,
# agenda/minutes): names in them are shortened to "First L." (#1468). People, places, organizations and grants are not
# meeting text. Local legislation and past weekly editions are filtered where they are read, before their text is cut (#5551).
_MEETING_TEXT_TYPES = frozenset({"meeting", "document", "meeting_document", "decision", "topic", "news"})


def convert_pg_result(pg_result: search_postgres.SearchResult) -> 'SearchResult':
    """Convert PostgreSQL SearchResult dataclass to SearchResult class"""
    title, description = pg_result.title, pg_result.description
    if pg_result.result_type in _MEETING_TEXT_TYPES:
        meta = pg_result.metadata or {}
        juris = meta.get("jurisdiction") or meta.get("jurisdiction_name")
        # A school board's meeting: names become "[name]" (a resident there may be a student).
        school = is_school_board(juris, meta.get("jurisdiction_type"), pg_result.title, pg_result.subtitle)
        place = (meta.get("state_code"), juris, school)
        description = redact_text(description, *place)
        if pg_result.result_type in ("decision", "topic", "news"):
            title = redact_text(title, *place)
            # A decision's title never shows the address its own description hides (#5543).
            said = {"title": pg_result.title or "", "description": pg_result.description or ""}
            same = hide_same_addresses(said, {"title": title or "", "description": description or ""})
            title, description = same.get("title", title), same.get("description", description)
    return SearchResult(
        result_type=pg_result.result_type,
        title=title,
        subtitle=pg_result.subtitle,
        description=description,
        url=pg_result.url,
        score=pg_result.score,
        metadata=pg_result.metadata
    )


# NOTE: officials search moved to search_postgres.search_officials_pg
# (contact_official, title-aware). The old parquet/DuckDB-backed
# search_contacts_duckdb() and its search_contacts() HF/DuckDB wrapper were
# removed when the gold officials parquet feed
# (data/gold/states/<ST>/contact_official.parquet, consolidated
# data/gold/contact_official.parquet) was retired from the API serving layer.
# The unified /search endpoint now dispatches officials via
# search_postgres.search_officials_pg (result_type='leader') under the dedicated
# "leaders" response category, separate from the "persons" category (mdm_person).


async def _org_filter_where(
    state: Optional[str] = None,
    ntee_code: Optional[str] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    county_fips: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    org_types: Optional[List[str]] = None,
) -> tuple:
    """WHERE clause + params over ``mdm_organization m LEFT JOIN mdm_organization_nonprofit s``.

    Mirrors search_postgres.search_organizations_pg: location precedence
    jurisdiction_id > county_fips > city (all via the MDM org<->jurisdiction bridge)
    > bare state_code; then the org-type predicate (searchable types only, narrowed
    to ``org_types``), the NTEE prefix and the org-name FTS. Shared by
    count_organizations and count_organization_types so totals and facets agree.
    """
    norm_state = search_postgres.normalize_state_input(state)
    where_clauses: List[str] = []
    params: List[Any] = []
    param_idx = 1

    if jurisdiction_id:
        where_clauses.append(
            f"EXISTS (SELECT 1 FROM mdm_bridge_org_jurisdiction b "
            f"WHERE b.master_org_id = m.master_org_id AND b.jurisdiction_id = ${param_idx})"
        )
        params.append(jurisdiction_id)
        param_idx += 1
    elif county_fips and county_fips.strip():
        _county_names = await search_postgres.resolve_county_city_names(county_fips)
        county_pred = (
            f"m.master_org_id IN ("
            f"SELECT b.master_org_id FROM mdm_bridge_org_jurisdiction b "
            f"JOIN jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id "
            f"WHERE lower(j.name) = ANY(${param_idx}) "
            f"AND j.jurisdiction_type IN ('city','town')"
        )
        params.append([n.lower() for n in _county_names])
        param_idx += 1
        if norm_state:
            county_pred += f" AND j.state_code = ${param_idx}"
            params.append(norm_state.upper())
            param_idx += 1
        county_pred += ")"
        where_clauses.append(county_pred)
    elif city and city.strip():
        city_pred = (
            f"m.master_org_id IN ("
            f"SELECT b.master_org_id FROM mdm_bridge_org_jurisdiction b "
            f"JOIN jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id "
            f"WHERE lower(j.name) = lower(${param_idx}) "
            f"AND j.jurisdiction_type IN ('city','town')"
        )
        params.append(city.strip())
        param_idx += 1
        if norm_state:
            city_pred += f" AND j.state_code = ${param_idx}"
            params.append(norm_state.upper())
            param_idx += 1
        city_pred += ")"
        where_clauses.append(city_pred)
    elif norm_state:
        where_clauses.append(f"m.state_code = ${param_idx}")
        params.append(norm_state.upper())
        param_idx += 1

    # Same org-type predicate as search_organizations_pg (#1221).
    where_clauses.append(search_postgres.org_type_where(org_types))

    if ntee_code:
        where_clauses.append(f"s.ntee_code LIKE ${param_idx}")
        params.append(f"{ntee_code}%")
        param_idx += 1

    if query and query.strip():
        where_clauses.append(
            "to_tsvector('english', m.org_name) @@ "
            f"{search_postgres.text_tsquery(query, param_idx)}"
        )
        params.append(query)
        param_idx += 1

    return " AND ".join(where_clauses), params


def _satellite_scalar(column: str) -> str:
    """One primary-key lookup of a nonprofit satellite column.

    The satellite's primary key is ``master_org_id``. A count that LEFT JOINs
    the whole satellite plans as a sequential scan of every nonprofit row
    (#2148). A correlated lookup reads the one matching row instead.
    """
    return (
        f"(SELECT sat.{column} FROM mdm_organization_nonprofit sat "
        f"WHERE sat.master_org_id = m.master_org_id)"
    )


def _count_sql_without_satellite_join(sql: str) -> str:
    """Rewrite ``s.<column>`` predicates into primary-key lookups.

    Only the columns a count filters on (foundation code, NTEE) are rewritten.
    The alias inside the lookup is ``sat``, so the replacement cannot match itself.
    """
    for column in ("foundation_code", "ntee_code"):
        sql = sql.replace(f"s.{column}", _satellite_scalar(column))
    return sql


async def count_organizations(
    state: Optional[str] = None,
    ntee_code: Optional[str] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    county_fips: Optional[str] = None,
    org_types: Optional[List[str]] = None,
    jurisdiction_id: Optional[str] = None,
) -> int:
    """Count total organizations matching browse/search criteria.

    Uses the same predicates as search_postgres.search_organizations_pg, via
    _org_filter_where, so the browse-mode total agrees with the paginated org
    results. Satellite filters (foundation code, NTEE) are primary-key lookups,
    not a join of every nonprofit row (#2148). Result cached for 1 hour.
    """
    cache_key = (
        f"count_{state}_{ntee_code}_{query}_{city}_{county_fips}_{jurisdiction_id}_"
        f"{','.join(org_types or [])}"
    )

    # Check cache (1 hour TTL)
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_organizations") as span:
        span.set_attribute("search.has_state", bool(state))
        span.set_attribute("search.has_ntee", bool(ntee_code))
        span.set_attribute("search.has_query", bool(query and query.strip()))
        span.set_attribute("search.has_county", bool(county_fips and county_fips.strip()))
        span.set_attribute("search.org_types", ",".join(org_types or []))
        try:
            where_sql, params = await _org_filter_where(
                state, ntee_code, query, city, county_fips, jurisdiction_id, org_types
            )
            where_sql = _count_sql_without_satellite_join(where_sql)
            sql = f"""
                SELECT count(*)
                FROM mdm_organization m
                WHERE {where_sql}
            """

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)

            # Cache the result
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now

            return count
        except Exception as e:
            logger.error(f"Count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


# A facet count over a common word nationally ("church" ~300k matches) takes a
# few seconds even with the FTS GIN index; it is cached for an hour, and bounded
# here so the counts call never waits on it longer than this. On timeout the facet
# is omitted (the UI shows no count) rather than guessed.
ORG_TYPE_FACET_TIMEOUT_S = float(os.getenv("SEARCH_ORG_TYPE_FACET_TIMEOUT_S", "6.0"))
_org_type_facet_cache: Dict[str, tuple] = {}
ORG_TYPE_FACET_NEGATIVE_TTL_S = 60


async def count_organization_types(
    state: Optional[str] = None,
    ntee_code: Optional[str] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    county_fips: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    org_types: Optional[List[str]] = None,
) -> Optional[Dict[str, int]]:
    """Real per-sub-type organization counts for the same query/place scope (#1221).

    Returns ``{nonprofit, foundation, church, government, company, healthcare,
    education, political, selected}`` where ``selected`` is the exact total for
    the requested ``org_types`` (all searchable types when empty) — it never
    double-counts foundations, which are a subset of nonprofits. Facets ignore the
    org_type narrowing itself (standard faceting) but honour every other filter.
    Returns None on timeout/error so the caller omits the facet instead of guessing.

    Counts read ``mdm_organization`` only. ``foundation_code`` and ``ntee_code``
    are looked up by ``master_org_id`` so a state facet does not scan the
    nonprofit satellite (#2148).
    """
    cache_key = (
        f"{state}|{ntee_code}|{query}|{city}|{county_fips}|{jurisdiction_id}|"
        f"{','.join(org_types or [])}"
    )
    hit = _org_type_facet_cache.get(cache_key)
    if hit is not None and (datetime.now() - hit[0]).total_seconds() < 3600:
        return hit[1]

    with tracer.start_as_current_span("search.count_organization_types") as span:
        span.set_attribute("search.has_query", bool(query and query.strip()))
        span.set_attribute("search.has_state", bool(state))
        try:
            where_sql, params = await _org_filter_where(
                state, ntee_code, query, city, county_fips, jurisdiction_id, None
            )
            where_sql = _count_sql_without_satellite_join(where_sql)
            facet_cols = ",\n".join(
                "count(*) FILTER (WHERE "
                f"{_count_sql_without_satellite_join(pred.format(m='m.', s='s.'))}) AS {key}"
                for key, pred in search_postgres.ORG_TYPE_PREDICATES.items()
            )
            selected = _count_sql_without_satellite_join(
                search_postgres.org_type_where(org_types)
            )
            sql = f"""
                SELECT {facet_cols},
                       count(*) FILTER (WHERE {selected}) AS selected
                FROM mdm_organization m
                WHERE {where_sql}
            """
            pool = await search_postgres.get_db_pool()

            async def _run() -> Any:
                async with pool.acquire() as conn:
                    return await conn.fetchrow(sql, *params)

            row = await asyncio.wait_for(_run(), timeout=ORG_TYPE_FACET_TIMEOUT_S)
            out = {k: int(row[k] or 0) for k in [*search_postgres.ORG_TYPE_PREDICATES, 'selected']}
            _org_type_facet_cache[cache_key] = (datetime.now(), out)
            return out
        except TimeoutError:
            logger.warning(f"⏱️ org_type facet exceeded {ORG_TYPE_FACET_TIMEOUT_S}s — omitting")
            span.set_attribute("search.timed_out", True)
            # Short negative cache so a scope that always times out doesn't rerun the
            # heavy count on every request.
            _org_type_facet_cache[cache_key] = (
                datetime.now() - timedelta(seconds=3600 - ORG_TYPE_FACET_NEGATIVE_TTL_S),
                None,
            )
            return None
        except Exception as e:
            logger.error(f"org_type facet error: {e}")
            span.record_exception(e)
            return None



async def count_leaders(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    county_fips: Optional[str] = None,
) -> int:
    """Count government officials matching the leaders search filters.

    Mirrors the WHERE predicates of search_postgres.search_officials_pg
    (contact_official): the same state_code filter, the same additive
    `jurisdiction ILIKE %city%` city scope, and the same name/title/jurisdiction
    ILIKE for a query. Used to report an HONEST type_total for the "leaders"
    category so pagination (total_pages / has_next) reflects the real match
    count, not the fetched-list length.

    NOTE: search_officials_pg caps its candidate scan at OFFICIAL_CANDIDATE_CAP
    before ranking; this COUNT is uncapped, so for a very broad term it can
    legitimately exceed the number of rows the search returns. That is the
    intended behavior for an honest pager. Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    use_county = bool(county_fips and county_fips.strip())

    # Mirror the search's short-query early-return: a 1-char query with no
    # state/city/county scope is all noise -> 0 (the search returns []).
    if has_query and len(q) < 2 and not norm_state and not (city and city.strip()) and not use_county:
        return 0

    cache_key = f"count_leaders_{norm_state}_{city}_{county_fips}_{query}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_leaders") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            # county_fips SUPERSEDES city: widen to ANY of the county's city/town
            # names (ILIKE-matched), excluding county-level rows — mirrors
            # search_officials_pg. Unresolvable county -> FALSE (match nothing).
            if use_county:
                _county_names = await search_postgres.resolve_county_city_names(county_fips)
                if _county_names:
                    where_clauses.append(
                        f"(jurisdiction NOT ILIKE '%county%' "
                        f"AND jurisdiction ILIKE ANY(${idx}))"
                    )
                    params.append([f"%{n}%" for n in _county_names])
                    idx += 1
                else:
                    where_clauses.append("FALSE")
            elif city and city.strip():
                # Mirror search_officials_pg's city branch: exclude county-level
                # jurisdictions so a city count doesn't leak "<City> County" rows.
                where_clauses.append(
                    f"(jurisdiction ILIKE ${idx} AND jurisdiction NOT ILIKE '%county%')"
                )
                params.append(f"%{city.strip()}%")
                idx += 1

            if has_query:
                # Whole-word matching (#4634) mirrors search_officials_pg so
                # "oral health" never counts "Behavioral Health" officials.
                where_clauses.append(
                    f"((full_name ILIKE ${idx} AND full_name ~* ${idx + 1}) "
                    f"OR (title ILIKE ${idx} AND title ~* ${idx + 1}) "
                    f"OR (jurisdiction ILIKE ${idx} AND jurisdiction ~* ${idx + 1}))"
                )
                params.append(search_postgres.like_pattern(q))
                params.append(search_postgres.word_pattern(q))
                idx += 2

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM contact_official WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            # Raised like count_jurisdictions, so the caller leaves the total out instead of showing 0 (#5887).
            logger.error(f"Leaders count error: {e}")
            span.record_exception(e)
            raise


async def count_persons(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> int:
    """Count resolved people matching the persons search filters.

    Mirrors the WHERE predicates of search_postgres.search_persons_pg
    (mdm_person): the direct state_code filter, the jurisdiction_id /
    city scope through mdm_bridge_person_jurisdiction, the name ILIKE, and the
    org-name anti-join (NOT EXISTS on mdm_organization.org_name_norm). Counts
    DISTINCT resolved people (master_person_id) to match the search's
    DISTINCT ON (master_person_id) dedup.

    NOTE: search_persons_pg caps its candidate scan at PERSON_CANDIDATE_CAP
    before dedup/rank; this COUNT is uncapped, so for a broad term it can exceed
    the returned rows — intended for an honest pager. Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    # Mirror the search's short-query early-return.
    if has_query and len(q) < 2 and not norm_state:
        return 0

    cache_key = f"count_persons_{norm_state}_{city}_{jurisdiction_id}_{query}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_persons") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_jurisdiction", bool(jurisdiction_id))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"p.state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            if jurisdiction_id:
                where_clauses.append(
                    f"EXISTS (SELECT 1 FROM mdm_bridge_person_jurisdiction bj "
                    f"WHERE bj.person_uid = p.person_uid "
                    f"AND bj.jurisdiction_id = ${idx})"
                )
                params.append(jurisdiction_id)
                idx += 1
            elif city and city.strip():
                city_pred = (
                    f"p.person_uid IN ("
                    f"SELECT bj.person_uid FROM mdm_bridge_person_jurisdiction bj "
                    f"JOIN jurisdictions j ON j.jurisdiction_id = bj.jurisdiction_id "
                    f"WHERE lower(j.name) = lower(${idx}) "
                    f"AND j.jurisdiction_type IN ('city','town')"
                )
                params.append(city.strip())
                idx += 1
                if norm_state:
                    city_pred += f" AND j.state_code = ${idx}"
                    params.append(norm_state.upper())
                    idx += 1
                city_pred += ")"
                where_clauses.append(city_pred)

            if has_query:
                where_clauses.append(f"p.full_name ILIKE ${idx}")
                params.append(f"%{q}%")
                idx += 1

            # Same org-name anti-join the search applies.
            where_clauses.append(
                "NOT EXISTS (SELECT 1 FROM mdm_organization o "
                "WHERE o.org_name_norm = p.name_norm)"
            )

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            # Accurate-but-capped distinct count. We must count DISTINCT
            # master_person_id (mdm_person has ~6 source rows per resolved person, so
            # a raw row count over-reports ~6x and would falsely trip the cap for
            # small towns). DISTINCT can't short-circuit on a LIMIT — Postgres dedups
            # the whole matched set first — but this count is cached for 1h and runs
            # off the per-keystroke path, so accuracy beats latency here. The outer
            # LIMIT caps the returned total at PERSON_COUNT_CAP: a result == the cap
            # means "1000+" (the city has at least that many people); anything below
            # is the exact distinct count. The browse query (search_persons_pg) is the
            # per-request hot path and is optimized separately via PERSON_CANDIDATE_CAP.
            sql = f"""
                SELECT count(*) FROM (
                    SELECT DISTINCT p.master_person_id
                    FROM mdm_person p
                    WHERE {where_sql}
                    LIMIT {PERSON_COUNT_CAP}
                ) t
            """

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Persons count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def resolve_topic_tsquery(topic_id: int) -> Optional[str]:
    """Build an OR-tsquery from a named civic topic's label + keyword set.

    The named civic-topic catalog (public.civicsearch_topic) is a keyword cluster,
    not an FK to events, so the Advanced "Topic" filter narrows results by matching
    the topic's defining keywords. Returns a to_tsquery-safe ``'kw1 | kw2 | ...'``
    string (lowercase alphabetic lexemes, deduped), or None if the topic is unknown
    or has no usable terms. keyword_stats arrives as TEXT (the pool has no JSONB
    codec), so it is json.loads()'d like topics.py does.
    """
    try:
        pool = await search_postgres.get_db_pool()
        async with pool.acquire() as conn:
            # to_jsonb(t)->>'source' is a defensive read: it works on a serving
            # copy that predates the `source` column (issue #500).
            row = await conn.fetchrow(
                "SELECT name, keyword_stats, to_jsonb(t) ->> 'source' AS source "
                "FROM civicsearch_topic t WHERE topic_id = $1",
                topic_id,
            )
    except Exception as e:  # noqa: BLE001
        logger.error(f"resolve_topic_tsquery error: {e}")
        return None
    if not row:
        return None

    raw_kw = row["keyword_stats"]
    keywords: List[str] = []
    if isinstance(raw_kw, list):
        keywords = [str(k) for k in raw_kw]
    elif isinstance(raw_kw, str):
        try:
            parsed = json.loads(raw_kw)
            if isinstance(parsed, list):
                keywords = [str(k) for k in parsed]
        except (TypeError, ValueError):
            keywords = []

    if row["source"] == "curated":
        return _curated_topic_tsquery(row["name"], keywords)

    terms: List[str] = []
    seen: set[str] = set()
    for blob in [row["name"], *keywords]:
        if not blob:
            continue
        # Split phrases into alphabetic word lexemes so the result is a clean,
        # injection-safe to_tsquery; len>=3 drops noise tokens ("of", "to").
        for tok in re.findall(r"[a-z]+", str(blob).lower()):
            if len(tok) >= 3 and tok not in seen:
                seen.add(tok)
                terms.append(tok)
    if not terms:
        return None
    return " | ".join(terms)


def _curated_topic_tsquery(name: Optional[str], keywords: List[str]) -> Optional[str]:
    """Phrase OR-tsquery for a curated topic (issue #500).

    Curated keywords are specific phrases ("data center", "server farm"), so each
    is matched as an ordered phrase (``data <-> center``) rather than split into
    loose words: splitting would make "data", "center" and "farm" match on their
    own. Only ``[a-z]+`` tokens are emitted, so the result is injection-safe for
    to_tsquery. The topic name is not added: it is a label, and the keywords
    already cover it. Returns None when no keyword yields a token.
    """
    parts: List[str] = []
    seen: set[str] = set()
    for kw in keywords:
        toks = re.findall(r"[a-z]+", str(kw).lower())
        if not toks:
            continue
        frag = " <-> ".join(toks)
        if frag not in seen:
            seen.add(frag)
            parts.append(f"({frag})" if len(toks) > 1 else frag)
    if not parts:
        return None
    return " | ".join(parts)


# EveryOrg cause -> keyword vocabulary. KEEP IN SYNC with the dbt models
# int_meeting_cause / int_transcript_keyword_cause / int_decision_cause (same
# editorial civic vocabulary, NOT fabricated data). Multi-word entries are matched
# as ordered phrases (<->) so e.g. "mental health" doesn't fire on bare "health".
CAUSE_KEYWORDS: Dict[str, List[str]] = {
    'animals': ['animal', 'animals', 'pet', 'pets', 'animal shelter', 'wildlife', 'veterinary', 'leash'],
    'arts': ['arts', 'culture', 'cultural', 'museum', 'theater', 'theatre', 'mural', 'gallery', 'public art'],
    'climate': ['climate', 'emissions', 'greenhouse gas', 'carbon', 'sustainability', 'resilience', 'renewable energy', 'solar'],
    'disasters': ['disaster', 'emergency', 'hurricane', 'tornado', 'flood', 'fema', 'evacuation', 'disaster relief'],
    'education': ['education', 'school', 'schools', 'student', 'students', 'teacher', 'classroom', 'curriculum', 'literacy'],
    'environment': ['environment', 'environmental', 'pollution', 'conservation', 'recycling', 'wetland', 'watershed', 'habitat'],
    'foodbanks': ['food bank', 'hunger', 'food insecurity', 'food pantry', 'nutrition', 'meals'],
    'health': ['health', 'healthcare', 'hospital', 'clinic', 'medical', 'public health', 'vaccine'],
    'humanitarian': ['humanitarian', 'refugee', 'humanitarian aid', 'displaced'],
    'justice': ['justice', 'civil rights', 'equity', 'discrimination', 'police reform', 'reentry'],
    'lgbt': ['lgbtq', 'lgbt', 'transgender', 'pride'],
    'mental-health': ['mental health', 'suicide', 'counseling', 'behavioral health', 'addiction', 'substance abuse'],
    'religion': ['church', 'faith', 'religious', 'congregation', 'ministry', 'worship'],
    'seniors': ['senior', 'seniors', 'elderly', 'aging', 'retirement', 'medicare'],
    'water': ['drinking water', 'wastewater', 'sewer', 'watershed', 'stormwater', 'clean water'],
    'women': ['women', 'gender', 'maternal', 'domestic violence'],
    'youth': ['youth', 'children', 'juvenile', 'after-school', 'childcare', 'recreation'],
}


def resolve_cause_tsquery(cause_id: str) -> Optional[str]:
    """Build an OR-tsquery from an EveryOrg cause's curated keyword set.

    The Advanced "Cause" filter is the cause counterpart to resolve_topic_tsquery:
    it narrows decisions/meetings/topics by the cause's defining keywords. Each
    keyword becomes an injection-safe term — single word as a lexeme, multi-word as
    an ordered phrase (``word1<->word2``) so generic heads ("health") don't fire on
    every mention. Returns a ``to_tsquery``-safe ``'t1 | t2 | ...'`` string, or None
    for an unknown cause / no usable terms. Synchronous: reads an in-process dict,
    no DB round-trip (unlike resolve_topic_tsquery).
    """
    keywords = CAUSE_KEYWORDS.get((cause_id or "").strip().lower())
    if not keywords:
        return None
    terms: List[str] = []
    seen: set[str] = set()
    for kw in keywords:
        toks = [t for t in re.findall(r"[a-z]+", kw.lower()) if len(t) >= 3]
        if not toks:
            continue
        term = "<->".join(toks) if len(toks) > 1 else toks[0]
        if term not in seen:
            seen.add(term)
            terms.append(term)
    if not terms:
        return None
    return " | ".join(terms)


def require_cause_tsquery(cause_id: str) -> str:
    """Resolve ``cause_id`` or raise HTTP 400 for unknown / NTEE codes (#578).

    Search and decisions browse both call this so an unresolved cause never
    silently drops the filter (label would still name the cause).
    """
    q = resolve_cause_tsquery(cause_id)
    if not q:
        raise HTTPException(
            status_code=400,
            detail=f"unknown cause_id {cause_id}",
        )
    return q


async def count_events(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    topic_tsquery: Optional[str] = None,
    county_fips: Optional[str] = None,
    body_type: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count meetings matching the events search filters.

    Mirrors the WHERE predicates of search_postgres.search_events_pg over BOTH
    legs of the merged Meetings feed, so the type_total matches the results:

    1. ANALYZED — public.event_meeting: the same state_code filter, the same
       exact-name city scope (jurisdiction_name OR city), and the same
       body/jurisdiction/summary/city whole-word match (word_pattern, + child-decision FTS) for a query.
    2. UNANALYZED — DISTINCT video_id from public.event_documents where
       event_id IS NULL, same state/city scope, query = a match in the
       title or the text (search_postgres.transcript_rows_sql), EXCLUDING video_ids
       already present in event_meeting (NOT EXISTS), so the dedup matches
       search_events_pg.

    Without the unanalyzed leg the tab would read 0 for transcript-only cities
    (e.g. Atlanta) while results still appear. Used to report an HONEST
    type_total — the lightweight tab-counts call sends limit=1, which would
    otherwise cap the fetched-length estimate at 1.

    event_meeting is small (~6k rows); the unanalyzed DISTINCT-video_id count is
    bounded by the state/city filters + the to_tsvector('english', content)
    expression GIN index. Cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_events_{norm_state}_{city}_{county_fips}_{query}_{topic_tsquery}_{body_type}_{dates}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_events") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            # Shared parameter bag for the two-leg count. asyncpg uses positional
            # $n, so each value is registered once and its index reused.
            params: List[Any] = []

            q_like_idx = q_fts_idx = q_word_idx = None
            if has_query:
                params.append(search_postgres.like_pattern(q))
                q_like_idx = len(params)
                params.append(search_postgres.expand_phrase_spellings(q))
                q_fts_idx = len(params)
                params.append(search_postgres.word_pattern(q))
                q_word_idx = len(params)

            state_idx = None
            if norm_state:
                params.append(norm_state.upper())
                state_idx = len(params)

            # county_fips SUPERSEDES city: resolve the county's city/town name set
            # once and register it as a single lower-cased text[] param, reused by
            # both legs. Empty names -> match NOTHING (FALSE), never the state.
            use_county = bool(county_fips and county_fips.strip())
            county_names_lower_idx = None
            if use_county:
                _county_names = await search_postgres.resolve_county_city_names(county_fips)
                if _county_names:
                    params.append([n.lower() for n in _county_names])
                    county_names_lower_idx = len(params)

            city_idx = None
            if not use_county and city and city.strip():
                params.append(city.strip())
                city_idx = len(params)

            # Civic-topic filter (mirrors search_events_pg topic narrowing).
            topic_idx = None
            if topic_tsquery:
                params.append(topic_tsquery)
                topic_idx = len(params)

            # Governing-body filter (#2822): same EXISTS on meeting_body_type in every leg.
            body_idx = None
            if body_type:
                params.append(body_type)
                body_idx = len(params)

            # ---- Analyzed leg (event_meeting) ----
            em_where: List[str] = []
            if has_query:
                # Mirror search_events_pg: a meeting counts when its own text
                # matches OR when a child decision (linked by c1_event_id) matches
                # the same English-FTS used by count_decisions.
                em_where.append(
                    f"(em.body_name ~* ${q_word_idx} OR em.jurisdiction_name ~* ${q_word_idx} "
                    f"OR em.meeting_summary ~* ${q_word_idx} OR em.city ~* ${q_word_idx} "
                    f"OR EXISTS (SELECT 1 FROM event_decision d "
                    f"WHERE d.c1_event_id = em.c1_event_id "
                    f"AND d.search_tsv @@ {search_postgres.text_tsquery(q, q_fts_idx)}))"
                )
            if state_idx:
                em_where.append(f"em.state_code = ${state_idx}")
            if use_county:
                if county_names_lower_idx:
                    em_where.append(
                        f"(lower(em.jurisdiction_name) = ANY(${county_names_lower_idx}) "
                        f"OR lower(em.city) = ANY(${county_names_lower_idx}))"
                    )
                else:
                    em_where.append("FALSE")
            elif city_idx:
                em_where.append(
                    f"(lower(em.jurisdiction_name) = lower(${city_idx}) "
                    f"OR lower(em.city) = lower(${city_idx}))"
                )
            if topic_idx:
                em_where.append(
                    f"(to_tsvector('english', COALESCE(em.body_name, '') || ' ' "
                    f"|| COALESCE(em.meeting_summary, '') || ' ' || COALESCE(em.jurisdiction_name, '')) "
                    f"@@ to_tsquery('english', ${topic_idx}) "
                    f"OR EXISTS (SELECT 1 FROM event_decision d "
                    f"WHERE d.c1_event_id = em.c1_event_id "
                    f"AND d.search_tsv @@ to_tsquery('english', ${topic_idx})))"
                )
            if body_idx:
                em_where.append(search_postgres.meeting_body_exists("em.video_id", body_idx))
            em_where.extend(
                search_postgres.date_range_where(search_postgres.MEETING_DAY.format(m="em"), dates, params, iso_text=True)
            )
            em_where_sql = " AND ".join(em_where) if em_where else "TRUE"

            # ---- Unanalyzed leg (every meeting-video not already analyzed) ----
            # Each event_documents row is a transcribed meeting video. We count
            # every distinct video that isn't already an analyzed event_meeting
            # (the NOT EXISTS dedup below), so the Meetings total reflects all
            # meeting sessions, not only the AI-analyzed slice. (Previously gated
            # on event_id IS NULL, which dropped ~99k videos linked to an event
            # but not analyzed.)
            ed_where: List[str] = []
            if state_idx:
                ed_where.append(f"ed.state_code = ${state_idx}")
            if use_county:
                if county_names_lower_idx:
                    ed_where.append(
                        f"(lower(ed.jurisdiction_name) = ANY(${county_names_lower_idx}) "
                        f"OR lower(ed.city) = ANY(${county_names_lower_idx}))"
                    )
                else:
                    ed_where.append("FALSE")
            elif city_idx:
                ed_where.append(
                    f"(lower(ed.jurisdiction_name) = lower(${city_idx}) "
                    f"OR lower(ed.city) = lower(${city_idx}))"
                )
            if topic_idx:
                ed_where.append(f"to_tsvector('english', ed.content) @@ to_tsquery('english', ${topic_idx})")
            if body_idx:
                ed_where.append(search_postgres.meeting_body_exists("ed.video_id", body_idx))
            ed_day = search_postgres.text_day("ed.event_date", bool(has_query or topic_idx))
            ed_where.extend(search_postgres.date_range_where(ed_day, dates, params))
            # Same dedup as search_events_pg: exclude videos already analyzed.
            ed_where.append(
                "NOT EXISTS (SELECT 1 FROM event_meeting em2 WHERE em2.video_id = ed.video_id)"
            )
            ed_where_sql = " AND ".join(ed_where)

            # #1007: meetings found only through a verbatim meeting passage (data_center_meeting_mention),
            # the same third leg search_events_pg returns, so the tab total matches the list.
            if has_query:
                _match = search_postgres.text_tsquery(q, q_fts_idx)
            elif topic_idx:
                _match = f"to_tsquery('english', ${topic_idx})"
            else:
                _match = None
            dm_where_sql = search_postgres.meeting_passage_where(
                match_sql=_match,
                state_idx=state_idx,
                city_idx=city_idx,
                use_county=use_county,
                county_names_lower_idx=county_names_lower_idx,
                body_idx=body_idx,
                date_where=search_postgres.date_range_where("dm.meeting_date", dates, params) if _match else [],
            )
            dm_count_sql = (
                f"+ (SELECT count(DISTINCT dm.video_id) FROM data_center_meeting_mention dm WHERE {dm_where_sql})"
                if dm_where_sql
                else ""
            )
            def count_sql(keyed: bool) -> str:
                # #3271: count meetings (meeting_key), not copies, with search_events_pg's own fragments.
                ed_key = search_postgres.meeting_key_sql("ed.video_id", keyed)
                ed_where_k = (
                    f"{ed_where_sql} AND {search_postgres.not_copy_of_sql('ed.video_id', 'event_meeting')}"
                    if keyed
                    else ed_where_sql
                )
                return f"""
                SELECT
                    (SELECT count(*) FROM event_meeting em WHERE {em_where_sql})
                  + (SELECT count(DISTINCT {ed_key})
                       FROM {search_postgres.transcript_rows_sql(q_like_idx, q_fts_idx, search_postgres.is_phrase_query(q))} WHERE {ed_where_k})
                  {dm_count_sql}
            """

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                try:
                    count = await conn.fetchval(
                        await search_postgres.phrase_on_stored_tsv(conn, count_sql(keyed=True), q), *params
                    )
                except Exception as map_err:  # only the missing map is retried
                    if not search_postgres.is_missing_meeting_source_map(map_err):
                        raise
                    logger.warning("meeting_source_map not published; meetings counted per copy: {}", map_err)
                    count = await conn.fetchval(
                        await search_postgres.phrase_on_stored_tsv(conn, count_sql(keyed=False), q), *params
                    )

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Events count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_decisions(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    question_id: Optional[str] = None,
    topic_tsquery: Optional[str] = None,
    county_fips: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count governance decisions matching the decisions search filters.

    Mirrors the WHERE predicates of search_postgres.search_decisions_pg over
    public.event_decision: the same state_code filter, the same exact-name city
    scope (jurisdiction_name OR city), and the same English-FTS over
    headline/decision_statement/primary_theme for a query. Used to report an
    HONEST type_total for "decisions" so the count is independent of the caller's
    limit — the lightweight tab-counts call sends limit=1, which would otherwise
    cap the fetched-length estimate at 1 in single-type browse mode.

    event_decision is small (~9k rows) so this uncapped count(*) is sub-millisecond.
    Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_decisions_{norm_state}_{city}_{county_fips}_{query}_{question_id}_{topic_tsquery}_{dates}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_decisions") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"d.state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            # county_fips SUPERSEDES city (see search_decisions_pg). Unresolvable
            # county -> FALSE (match nothing), never widen to the state.
            if county_fips and county_fips.strip():
                _county_names = await search_postgres.resolve_county_city_names(county_fips)
                if _county_names:
                    where_clauses.append(
                        f"(lower(d.jurisdiction_name) = ANY(${idx}) "
                        f"OR lower(d.city) = ANY(${idx}))"
                    )
                    params.append([n.lower() for n in _county_names])
                    idx += 1
                else:
                    where_clauses.append("FALSE")
            elif city and city.strip():
                where_clauses.append(
                    f"(lower(d.jurisdiction_name) = lower(${idx}) OR lower(d.city) = lower(${idx}))"
                )
                params.append(city.strip())
                idx += 1

            if has_query:
                # d.search_tsv: persisted GIN-indexed tsvector on event_decision
                # (headline||decision_statement||primary_theme) — index-backed
                # replacement for the old ad-hoc to_tsvector, matching
                # search_decisions_pg.
                where_clauses.append(
                    f"(d.search_tsv @@ {search_postgres.text_tsquery(q, idx)})"
                )
                params.append(q)
                idx += 1

            if question_id:
                # Mirror search_decisions_pg: only decisions instantiating the question.
                where_clauses.append(
                    f"EXISTS (SELECT 1 FROM question_instance qi "
                    f"WHERE qi.source_type = 'local_decision' "
                    f"AND qi.source_id = d.event_decision_id "
                    f"AND qi.question_id = ${idx})"
                )
                params.append(question_id)
                idx += 1

            if topic_tsquery:
                # Mirror search_decisions_pg civic-topic narrowing.
                where_clauses.append(f"d.search_tsv @@ to_tsquery('english', ${idx})")
                params.append(topic_tsquery)
                idx += 1

            where_clauses.extend(search_postgres.decision_date_exists(dates, params, "d.c1_event_id"))

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM event_decision d WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Decisions count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_bills(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count meeting-referenced legislation matching the bills search filters.

    Mirrors the WHERE predicates of search_postgres.search_bills_pg over
    public.event_bill: the same state_code filter, the same exact-name city scope
    (jurisdiction_name OR city), and the same title-FTS / official_number LIKE for
    a query. Used to report an HONEST type_total for "bills" so the count is
    independent of the caller's limit — the tab-counts call sends limit=1, which
    would otherwise cap the fetched-length estimate at 1 in single-type browse.

    event_bill is small (~14k rows) so this uncapped count(*) is sub-second.
    Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_bills_{norm_state}_{city}_{query}_{dates}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_bills") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            if city and city.strip():
                where_clauses.append(
                    f"(lower(jurisdiction_name) = lower(${idx}) OR lower(city) = lower(${idx}))"
                )
                params.append(city.strip())
                idx += 1

            if has_query:
                where_clauses.append(
                    f"(to_tsvector('english', COALESCE(title, '')) "
                    f"@@ {search_postgres.text_tsquery(q, idx)} "
                    f"OR LOWER(official_number) LIKE LOWER(${idx + 1}))"
                )
                params.append(q)
                params.append(search_postgres.like_pattern(q))
                idx += 2

            where_clauses.extend(search_postgres.decision_date_exists(dates, params, "event_bill.c1_event_id"))

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM event_bill WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)

            # search_bills_pg also surfaces OpenStates legislation from the `bills`
            # serving relation (title-FTS, query-gated, state-only). Count those too
            # so the badge reflects the FULL bills match set, not just event_bill —
            # otherwise "fluoride" reads "Bills 4" while the tab shows 100+. Title
            # FTS is GIN-indexed (sub-ms); wrapped so it degrades to the event_bill
            # count where `bills` isn't published.
            if has_query:
                try:
                    leg_params: List[Any] = [q]
                    leg_state = ""
                    if norm_state:
                        leg_params.append(norm_state.upper())
                        leg_state = " AND state_code = $2"
                    leg_state += "".join(
                        f" AND {c}" for c in search_postgres.date_range_where("latest_action_date", dates, leg_params)
                    )
                    leg_sql = (
                        "SELECT count(*) FROM bills "
                        "WHERE to_tsvector('english', coalesce(title, '')) "
                        f"@@ plainto_tsquery('english', $1){leg_state}"
                    )
                    async with pool.acquire() as conn:
                        leg_count = await conn.fetchval(leg_sql, *leg_params)
                    count += int(leg_count or 0)
                except Exception as leg_err:
                    logger.debug(f"Legislative bills count skipped: {leg_err}")

            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Bills count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_documents(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    county_fips: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count meeting transcripts matching the documents search filters.

    Mirrors the WHERE predicates of search_postgres.search_documents_pg over
    public.event_documents: the same state_code filter, the same exact-name city
    scope (jurisdiction_name OR city), and the same full-text match on the
    EXPRESSION to_tsvector('english', content) (backed by the expression GIN index
    event_documents_content_fts_idx, so this count is index-backed and fast even
    though the search's ts_headline/ts_rank work is not). Reports an HONEST
    type_total for "documents" so the count is independent of the caller's limit.

    Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_documents_{norm_state}_{city}_{county_fips}_{query}_{dates}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_documents") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            # county_fips SUPERSEDES city (see search_documents_pg). Unresolvable
            # county -> FALSE (match nothing), never widen to the state.
            if county_fips and county_fips.strip():
                _county_names = await search_postgres.resolve_county_city_names(county_fips)
                if _county_names:
                    where_clauses.append(
                        f"(lower(jurisdiction_name) = ANY(${idx}) "
                        f"OR lower(city) = ANY(${idx}))"
                    )
                    params.append([n.lower() for n in _county_names])
                    idx += 1
                else:
                    where_clauses.append("FALSE")
            elif city and city.strip():
                where_clauses.append(
                    f"(lower(jurisdiction_name) = lower(${idx}) OR lower(city) = lower(${idx}))"
                )
                params.append(city.strip())
                idx += 1

            if has_query:
                where_clauses.append(
                    f"to_tsvector('english', content) @@ {search_postgres.text_tsquery(q, idx)}"
                )
                params.append(search_postgres.expand_phrase_spellings(q))
                idx += 1

            where_clauses.extend(search_postgres.date_range_where(search_postgres.text_day("event_date", has_query), dates, params))

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            # #3271: an Open Publica copy whose meeting's main copy has a transcript isn't counted (nor listed).
            keyed_where = f"{where_sql} AND {search_postgres.not_copy_of_sql('event_documents.video_id', 'event_documents')}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                try:
                    count = await conn.fetchval(
                        await search_postgres.phrase_on_stored_tsv(
                            conn, f"SELECT count(*) FROM event_documents WHERE {keyed_where}", q
                        ),
                        *params,
                    )
                except Exception as map_err:  # only the missing map is retried
                    if not search_postgres.is_missing_meeting_source_map(map_err):
                        raise
                    logger.warning("meeting_source_map not published; transcripts counted per copy: {}", map_err)
                    count = await conn.fetchval(
                        await search_postgres.phrase_on_stored_tsv(
                            conn, f"SELECT count(*) FROM event_documents WHERE {where_sql}", q
                        ),
                        *params,
                    )

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Documents count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_meeting_documents(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    document_type: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count official meeting documents matching the search filters.

    Mirrors the WHERE predicates of search_postgres.search_meeting_documents_pg
    over public.event_meeting_document: the same state_code filter, the same
    whitelisted document_type filter, the same jurisdiction_id-slug city scope, and
    the same full-text match against the STORED content_tsv vector (GIN-indexed).
    Reports an HONEST type_total for "meeting_documents" so the count is
    independent of the caller's limit. Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_meeting_documents_{norm_state}_{city}_{document_type}_{query}_{dates}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_meeting_documents") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            if document_type and document_type.strip().lower() in {'agenda', 'minutes', 'attachment'}:
                where_clauses.append(f"document_type = ${idx}")
                params.append(document_type.strip().lower())
                idx += 1

            if city and city.strip():
                where_clauses.append(
                    "regexp_replace(lower(regexp_replace(jurisdiction_id, '_[^_]*$', '')), "
                    f"'[^a-z0-9]+', ' ', 'g') = lower(${idx})"
                )
                params.append(city.strip())
                idx += 1

            if has_query:
                where_clauses.append(
                    "to_tsvector('english', coalesce(content, '') || ' ' || coalesce(meeting_title, '') "
                    "|| ' ' || coalesce(body_name, '')) "
                    f"@@ {search_postgres.text_tsquery(q, idx)}"
                )
                params.append(search_postgres.expand_phrase_spellings(q))
                idx += 1

            where_clauses.extend(search_postgres.date_range_where(search_postgres.text_day("doc_date", has_query), dates, params))

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM event_meeting_document WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Meeting documents count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_topics(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    topic_tsquery: Optional[str] = None,
) -> int:
    """Count meeting topics matching the topics search filters.

    Mirrors the WHERE predicates of search_postgres.search_topics_pg over
    public.event_topic: the same state_code filter, the same exact-name city scope
    (jurisdiction_name OR city), and the same headline/theme FTS + theme ILIKE for
    a query. event_topic is small (~12k rows) so this count(*) is sub-second.
    Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_topics_{norm_state}_{city}_{query}_{topic_tsquery}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_topics") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if norm_state:
                where_clauses.append(f"state_code = ${idx}")
                params.append(norm_state.upper())
                idx += 1

            if city and city.strip():
                where_clauses.append(
                    f"(lower(jurisdiction_name) = lower(${idx}) OR lower(city) = lower(${idx}))"
                )
                params.append(city.strip())
                idx += 1

            if has_query:
                where_clauses.append(
                    f"(to_tsvector('english', COALESCE(headline, '') || ' ' || "
                    f"COALESCE(primary_theme, '')) @@ plainto_tsquery('english', ${idx}) "
                    f"OR primary_theme ILIKE ${idx + 1})"
                )
                params.append(q)
                params.append(f"%{q}%")
                idx += 2

            if topic_tsquery:
                # Mirror search_topics_pg civic-topic narrowing.
                where_clauses.append(
                    f"to_tsvector('english', COALESCE(headline, '') || ' ' || "
                    f"COALESCE(primary_theme, '')) @@ to_tsquery('english', ${idx})"
                )
                params.append(topic_tsquery)
                idx += 1

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM event_topic WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            # The site's own topics lead the list, so they are in its count (#5568).
            count = int(count or 0) + len(search_postgres.own_topic_results(query, topic_tsquery))
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Topics count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_causes(query: Optional[str] = None) -> int:
    """Count NTEE causes matching the causes search filter.

    Mirrors the WHERE predicates of search_postgres.search_causes_pg over
    public.tag (vocabulary='ntee'): the label/description FTS + source_code ILIKE
    for a query. tag(ntee) is a tiny bounded vocabulary (~200 rows). Causes carry
    no geography, so there is no state/city filter. Result cached for 1 hour.
    """
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_causes_{query}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_causes") as span:
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = ["vocabulary = 'ntee'"]
            params: List[Any] = []
            idx = 1

            if has_query:
                where_clauses.append(
                    f"(to_tsvector('english', COALESCE(label, '') || ' ' || "
                    f"COALESCE(description, '')) @@ plainto_tsquery('english', ${idx}) "
                    f"OR source_code ILIKE ${idx + 1})"
                )
                params.append(q)
                params.append(f"%{q}%")
                idx += 2

            where_sql = " AND ".join(where_clauses)
            sql = f"SELECT count(*) FROM tag WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Causes count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_questions(query: Optional[str] = None, question_id: Optional[str] = None) -> int:
    """Count policy questions matching the questions search filter.

    Mirrors the WHERE predicate of search_postgres.search_questions_pg over
    public.policy_question: the canonical_text ILIKE for a query (browse counts the
    whole registry). The policy-question registry is a small curated/clustered set
    (no FTS index needed) and carries no geography, so there is no state/city
    filter. Result cached for 1 hour.
    """
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_questions_{query}_{question_id}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_questions") as span:
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if question_id:
                # Question filter (Advanced): pin to the single chosen question
                # (mirrors search_questions_pg's question_id predicate). The exact
                # question may not be featured, so this is NOT gated on is_featured.
                where_clauses.append(f"question_id = ${idx}")
                params.append(question_id)
                idx += 1
            else:
                # For now the whole site focuses on the curated/pinned "big questions"
                # only — mirror search_questions_pg and count just the featured set.
                where_clauses.append("is_featured = true")

                if has_query:
                    # Mirror search_questions_pg: match canonical_text OR any alias
                    # (e.g. 'airbnb'/'vrbo' -> short-term-rental question) so the
                    # tab count agrees with the returned results.
                    where_clauses.append(
                        f"(canonical_text ILIKE ${idx} "
                        f"OR EXISTS (SELECT 1 FROM unnest(aliases) a WHERE a ILIKE ${idx}))"
                    )
                    params.append(f"%{q}%")
                    idx += 1

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM policy_question WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Questions count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_grants(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> int:
    """Count nonprofit grants matching the grants search filters (CAPPED).

    Mirrors the WHERE predicates of search_postgres.search_grants_pg over
    public.grant: grantor-location scope (jurisdiction_id via the org bridge, else
    indexed grantor_state_code / grantor_city_norm) and the grantor/grantee/purpose
    ILIKE for a query.

    public.grant is ~6.7M rows with NO full-text index, so an UNSCOPED count is a
    ~10s seq-scan (over the sub-search timeout). The caller therefore only invokes
    this when the search is LOCATION-SCOPED — those hit the indexed grantor columns
    and count in <0.5s. The count is additionally capped via a LIMIT subquery
    (GRANT_COUNT_CAP) so even a large state can't run long; a returned value == the
    cap means "this many or more". Result cached for 1 hour.
    """
    norm_state = search_postgres.normalize_state_input(state)
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_grants_{norm_state}_{city}_{jurisdiction_id}_{query}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_grants") as span:
        span.set_attribute("search.has_state", bool(norm_state))
        span.set_attribute("search.has_city", bool(city and city.strip()))
        span.set_attribute("search.has_jurisdiction", bool(jurisdiction_id))
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            # Grantor-location scope (mirrors search_grants_pg). jurisdiction_id
            # (exact) goes through the org bridge; else indexed direct columns.
            if jurisdiction_id:
                where_clauses.append(
                    f"grantor_master_org_id IN ("
                    f"SELECT master_org_id FROM mdm_bridge_org_jurisdiction "
                    f"WHERE jurisdiction_id = ${idx})"
                )
                params.append(jurisdiction_id)
                idx += 1
            else:
                if norm_state:
                    where_clauses.append(f"grantor_state_code = ${idx}")
                    params.append(norm_state.upper())
                    idx += 1
                if city and city.strip():
                    where_clauses.append(f"lower(grantor_city_norm) = lower(${idx})")
                    params.append(city.strip())
                    idx += 1

            if has_query:
                where_clauses.append(
                    f"((grantor_name ILIKE ${idx} AND grantor_name ~* ${idx + 1}) "
                    f"OR (grantee_name ILIKE ${idx} AND grantee_name ~* ${idx + 1}) "
                    f"OR (purpose ILIKE ${idx} AND purpose ~* ${idx + 1}))"
                )
                params.append(search_postgres.like_pattern(q))
                params.append(search_postgres.word_pattern(q))
                idx += 2

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            # Cap the work: stop counting once GRANT_COUNT_CAP matches are seen.
            sql = (
                f'SELECT count(*) FROM '
                f'(SELECT 1 FROM "grant" WHERE {where_sql} LIMIT {GRANT_COUNT_CAP}) t'
            )

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Grants count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


async def count_grant_opportunities(query: Optional[str] = None) -> int:
    """Count federal grant opportunities matching the search filter.

    Mirrors the WHERE predicates of search_postgres.search_grant_opportunities_pg
    over public.grant_opportunity: the title/agency/number ILIKE for a query.
    Opportunities carry no resolved geography, so (like the search) state/city are
    NOT applied — the feed is national. ~1.9k rows, so count(*) is sub-millisecond.
    Result cached for 1 hour.
    """
    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    cache_key = f"count_grant_opportunities_{query}"
    now = datetime.now()
    if cache_key in _count_cache:
        cached_time = _count_cache_ttl.get(cache_key)
        if cached_time and (now - cached_time).total_seconds() < 3600:
            return _count_cache[cache_key]

    with tracer.start_as_current_span("search.count_grant_opportunities") as span:
        span.set_attribute("search.has_query", has_query)
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            idx = 1

            if has_query:
                where_clauses.append(
                    f"(title ILIKE ${idx} OR agency_name ILIKE ${idx} "
                    f"OR opportunity_number ILIKE ${idx})"
                )
                params.append(f"%{q}%")
                idx += 1

            where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
            sql = f"SELECT count(*) FROM grant_opportunity WHERE {where_sql}"

            pool = await search_postgres.get_db_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(sql, *params)

            count = int(count or 0)
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"Grant opportunities count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)


def _typed_zip(q: Optional[str]) -> Optional[str]:
    """The 5-digit ZIP when the whole search is one, else None."""
    try:
        return normalize_zip(q or "")
    except ValueError:
        return None


async def count_jurisdictions(**filters: Any) -> int:
    """How many jurisdictions match the Places filters (#4145), the same rows search_jurisdictions_pg lists. Cached 1h.

    Raises when the query fails, so the caller leaves the total out instead of showing 0.
    """
    cache_key = f"count_jurisdictions_{sorted(filters.items())}"
    now = datetime.now()
    cached_time = _count_cache_ttl.get(cache_key)
    if cache_key in _count_cache and cached_time and (now - cached_time).total_seconds() < 3600:
        return _count_cache[cache_key]
    with tracer.start_as_current_span("search.count_jurisdictions") as span:
        count = await search_postgres.count_jurisdictions_pg(**filters)
        span.set_attribute("search.count", count)
        _count_cache[cache_key] = count
        _count_cache_ttl[cache_key] = now
        return count


async def count_news(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    dates: Optional[search_postgres.DateRange] = None,
) -> int:
    """Count news stories in scope after the serving-time name gate (the same rows search_news_pg lists). Cached 1h."""
    cache_key = f"count_news_{query}_{state}_{city}_{dates}"
    now = datetime.now()
    cached_time = _count_cache_ttl.get(cache_key)
    if cache_key in _count_cache and cached_time and (now - cached_time).total_seconds() < 3600:
        return _count_cache[cache_key]
    with tracer.start_as_current_span("search.count_news") as span:
        try:
            count = len(await search_postgres.news_matches(query, state, city, dates))
            span.set_attribute("search.count", count)
            _count_cache[cache_key] = count
            _count_cache_ttl[cache_key] = now
            return count
        except Exception as e:
            logger.error(f"News count error: {e}")
            span.record_exception(e)
            raise  # the caller leaves the total out; 0 would be made up (#5992)



async def count_newsletters(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    dates: search_postgres.DateRange | None = None,
) -> int:
    """Count past editions in scope, the rows search_newsletters_pg lists, with no cap (#4415). Cached 1h.

    A failure raises, so the caller leaves ``newsletters`` out of type_totals instead of showing 0 (#2124).
    """
    cache_key = f"count_newsletters_{query}_{state}_{city}_{dates}"
    now = datetime.now()
    cached_time = _count_cache_ttl.get(cache_key)
    if cache_key in _count_cache and cached_time and (now - cached_time).total_seconds() < 3600:
        return _count_cache[cache_key]
    with tracer.start_as_current_span("search.count_newsletters") as span:
        count = await search_postgres.count_newsletter_matches(query, state, city, dates)
        span.set_attribute("search.count", count)
        _count_cache[cache_key] = count
        _count_cache_ttl[cache_key] = now
        return count


async def _listing_count(name: str, count: Any, **scope: Any) -> int:
    """One listing count (#5252), kept for an hour. A failure raises, so the type is left out, never shown as 0."""
    cache_key = f"count_{name}_{sorted(scope.items())}"
    now = datetime.now()
    cached_time = _count_cache_ttl.get(cache_key)
    if cache_key in _count_cache and cached_time and (now - cached_time).total_seconds() < 3600:
        return _count_cache[cache_key]
    with tracer.start_as_current_span(f"search.count_{name}") as span:
        n = await count(**scope)
        span.set_attribute("search.count", n)
        _count_cache[cache_key] = n
        _count_cache_ttl[cache_key] = now
        return n


async def count_public_help(**scope: Any) -> int:
    return await _listing_count("public_help", search_help_events.count_help, **scope)


async def count_event_listings(**scope: Any) -> int:
    return await _listing_count("event_listings", search_help_events.count_events_listing, **scope)


# NOTE: organizations search moved to search_postgres.search_organizations_pg
# (mdm_organization JOIN mdm_organization_nonprofit). The old DuckDB/parquet
# search_organizations() reading nonprofits_organizations.parquet was removed
# from the API serving layer; unified_search dispatches orgs via the Postgres
# function. count_organizations() above provides the browse-mode total.


# NOTE: causes search moved to search_postgres.search_causes_pg (public.tag,
# vocabulary='ntee'). The old parquet-backed search_causes() was removed when
# data/gold/reference/causes_ntee_codes.parquet was retired.




async def _traced_subsearch(
    label: str,
    coro,
    *,
    q: Optional[str],
    state: Optional[str],
):
    """Await a single per-type sub-search inside its own child span.

    Each coroutine opens its OWN span so the fan-out works correctly under
    asyncio.gather (the span is entered and exited within the same awaited
    task, not shared across the concurrent tasks). Attributes are deliberately
    low-cardinality: we record q.length / has_query / state presence and the
    resulting count — never the raw user query string.
    """
    with tracer.start_as_current_span(f"search.{label}") as span:
        span.set_attribute("search.type", label)
        span.set_attribute("search.q.length", len(q.strip()) if q else 0)
        span.set_attribute("search.has_query", bool(q and q.strip()))
        span.set_attribute("search.has_state", bool(state))
        # Bound each sub-search so one slow type can't sink the whole fan-out.
        # On timeout we record it on the span and re-raise: the dispatcher's
        # return_exceptions=True path then logs it and degrades this type to
        # empty results, leaving the fast types intact.
        try:
            outcome = await asyncio.wait_for(coro, timeout=SUBSEARCH_TIMEOUT_S)
        except asyncio.TimeoutError:
            span.set_attribute("search.timed_out", True)
            span.set_attribute("search.timeout_s", SUBSEARCH_TIMEOUT_S)
            logger.warning(
                f"⏱️ {label} search exceeded {SUBSEARCH_TIMEOUT_S}s — degrading to empty results"
            )
            raise
        # gather(return_exceptions=True) would swallow this, but here we await
        # directly so a failure is recorded on the span then re-raised for the
        # dispatcher's per-type error handling.
        try:
            span.set_attribute("search.result.count", len(outcome))
        except TypeError:
            span.set_attribute("search.result.count", 0)
        return outcome


# #4141: set while unified_search re-runs a no-match query under its corrected spelling, so the retry never
# corrects again (one retry at most, and a corrected query is never re-corrected).
_SPELL_RETRY: contextvars.ContextVar[bool] = contextvars.ContextVar("search_spell_retry", default=False)


def _as_typed_total(type_totals: dict[str, int], results: list[Any]) -> int:
    """Matches for the query as typed (#4141).

    The documents leg corrects its own spelling when it finds nothing; rows it found under a corrected spelling are
    not matches for what the reader typed, so they don't count here.
    """
    docs_corrected = any(
        r.result_type == 'document' and (getattr(r, 'metadata', None) or {}).get('corrected_query')
        for r in results
    )
    return sum(
        v for k, v in type_totals.items()
        if isinstance(v, int) and not (k == 'documents' and docs_corrected)
    )


# The result types that carry a date, so a date range can filter them (#4268).
DATED_TYPES = frozenset({'meetings', 'decisions', 'documents', 'meeting_documents', 'bills', 'news', 'newsletters', 'events'})


@router.get("/search")
@router.get("/search/", include_in_schema=False)
@search_cache.cached_search  # #4139: repeat searches are answered from a bounded in-process cache
async def unified_search(
    q: Optional[str] = Query(None, description="Search query (optional - browse by filters if omitted)"),
    types: Optional[str] = Query(None, description="Comma-separated result types: leaders,persons,meetings,organizations,causes,jurisdictions,bills,topics,decisions,questions,documents,meeting_documents,grants,grant_opportunities,news,newsletters,public_help,events. Legacy aliases accepted: 'contacts'/'officials' -> 'leaders', 'people'/'person' -> 'persons'"),
    state: Optional[str] = Query(None, description="Filter by state (2-letter code)"),
    city: Optional[str] = Query(None, description="Filter by city name"),
    jurisdiction_id: Optional[str] = Query(None, description="Filter by exact jurisdiction_id (city, county, or state) — scopes orgs/persons/grants through the MDM jurisdiction bridges"),
    geoid: Optional[str] = Query(None, description="Filter jurisdictions by exact Census GEOID (Browse places deep links)"),
    county_fips: Optional[str] = Query(None, description="Broaden the geo scope to a whole county (5-digit FIPS, e.g. '01125'). SUPERSEDES `city`: the geo-scoped legs (meetings, decisions, documents, leaders, organizations) match ANY city/town in that county via public.jurisdiction_county_crosswalk."),
    body_type: Optional[BodyType] = Query(None, description="Governing body type that held the meeting (council, county_commission, school_board, planning_zoning, committee, board_of_health, parks_recreation, housing_authority, other_board). Narrows ONLY the meetings results and the meetings count in type_totals; other types ignore it (#2822)."),
    jurisdiction_levels: Optional[str] = Query(None, description="Comma-separated jurisdiction levels: city,county,town,village,school_district,special_district,state"),
    district_function: Optional[str] = Query(None, description="Comma-separated Census special-district function codes (e.g. '24' fire, '91' water, '52' libraries). Narrows the jurisdictions results to special districts with those functions (#2873); see /search/special-district-functions."),
    district_county: Optional[str] = Query(None, description="A county's jurisdiction_id. Narrows the jurisdictions results to special districts listed in that county (by the county of the district's mailing address, #2927). filters.district_county_name echoes the county's name from the matched districts."),
    min_population: Optional[int] = Query(None, ge=0, le=100_000_000, description="Keep jurisdictions with at least this many people (#4145). Places with no population on record, which include every town and special district, are left out. Jurisdictions only."),
    has_website: bool = Query(False, description="Keep jurisdictions with a website on record (#4145). Jurisdictions only."),
    ntee_code: Optional[str] = Query(None, description="Filter organizations by NTEE code"),
    org_type: Optional[str] = Query(None, description="Comma-separated organization sub-types (OR'd), applied to the organizations type: nonprofit, foundation (private foundations, IRS foundation_code 02/03/04), church (places of worship), government, company (businesses + companies), healthcare, education, political. Omit for every searchable org type."),
    facets: Optional[str] = Query(None, description="Comma-separated facet counts to compute. 'org_type' adds org_type_totals (real per-sub-type org counts for this query/place scope) when organizations is requested."),
    ein: Optional[str] = Query(None, description="Filter organizations by exact EIN (for direct organization links)"),
    session: Optional[str] = Query(None, description="Filter bills by legislative session"),
    document_type: Optional[str] = Query(None, description="Filter meeting_documents by type: 'agenda', 'minutes', or 'attachment'"),
    topic_id: Optional[int] = Query(None, description="Filter by a named civic topic (public.civicsearch_topic.topic_id) — narrows decisions/meetings/topics to that topic's keyword set"),
    cause_id: Optional[str] = Query(None, description="Filter by an EveryOrg cause slug (e.g. 'housing','education','mental-health') — narrows decisions/meetings/topics to that cause's keyword set, matched through child decisions then transcript content"),
    question_id: Optional[str] = Query(None, description="Filter by a policy question (public.policy_question.question_id) — narrows decisions to those instantiating it, plus the question itself"),
    limit: int = Query(20, ge=1, le=100, description="Maximum results per type"),
    offset: int = Query(0, ge=0, description="Number of results to skip (for pagination)"),
    page: int = Query(1, ge=1, description="Page number (alternative to offset)"),
    enrich: bool = Query(False, description="Enable API enrichment (slower - fetches logos, causes from Every.org)"),
    counts_only: bool = Query(False, description="Counts only (#1225): skip every row search (and its snippets) and return type_totals holding only the types a count query actually counted. A type with no count query here (e.g. persons/grants with no query or place; leaders is counted unscoped in counts_only mode, #5884) is omitted, never estimated from a capped row fetch; results stay empty. For the home 'Search in' picker badges."),
    name_starts: bool = Query(False, description="The words are a place name still being typed (#5568): jurisdictions match when their name starts with them ('tusca', 'auburn, a'), and Census areas that aren't a government are left out. Jurisdictions only."),
    per_type: bool = Query(False, description="When true, return up to `limit` results per requested type instead of slicing the merged list to `limit` total. Keeps typeahead previews balanced across categories."),
    date_from: Optional[date] = Query(None, description="First day, YYYY-MM-DD, included (#4268). Keeps meetings, decisions, documents, meeting_documents, bills, news, newsletters (by week) and events dated on or after it. While a range is set, types with no date are left out, and a record with no date never matches."),
    date_to: Optional[date] = Query(None, description="Last day, YYYY-MM-DD, included (#4268). 422 when it is before date_from."),
    sort: str = Query('relevance', description="Sort order: relevance, name-asc, name-desc, revenue-asc, revenue-desc, assets-asc, assets-desc")
):
    """
    Unified search across all data types

    Search for leaders (officials), persons, meetings, organizations, bills, and
    causes in one query.
    **NEW:** Query is now optional - you can browse by state/type without searching!
    
    **Pagination:**
    - Use `offset` to skip results: `offset=20` skips first 20 results
    - Or use `page` with `limit`: `page=2&limit=20` gets results 21-40
    - `offset` takes precedence if both are provided
    
    **Examples:**
    - `/api/search?q=dental` - Search everything for "dental"
    - `/api/search?types=organizations&state=GA` - Browse all orgs in Georgia
    - `/api/search?q=budget&types=meetings` - Search only meetings
    - `/api/search?q=health&state=AL` - Search in Alabama only
    - `/api/search?q=education&types=organizations,causes` - Search orgs and causes
    - `/api/search?q=health&state=MA&page=2&limit=20` - Page 2 of MA health results
    - `/api/search?q=healthcare&types=bills&state=MA` - Search bills in Massachusetts
    """
    # #4141: the call's own arguments, kept before any is rewritten, for the corrected-spelling retry below.
    _call_args = dict(locals())
    # 🔍 DEBUG LOGGING - Log all incoming request parameters
    logger.info(f"🔍 SEARCH REQUEST: q={q!r}, types={types!r}, state={state!r}, city={city!r}, county_fips={county_fips!r}, jurisdiction_id={jurisdiction_id!r}, jurisdiction_levels={jurisdiction_levels!r}, ntee_code={ntee_code!r}, ein={ein!r}, session={session!r}, topic_id={topic_id!r}, question_id={question_id!r}, limit={limit}, offset={offset}, page={page}, enrich={enrich}, sort={sort!r}")
    
    dates = (date_from, date_to) if date_from or date_to else None
    if date_from and date_to and date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")

    try:
        # Calculate offset from page if offset not explicitly provided
        if offset == 0 and page > 1:
            offset = (page - 1) * limit
        
        # Parse requested types, normalizing legacy aliases to the current scheme.
        # People are now split into two distinct categories:
        #   - "leaders"  -> government officials (contact_official)
        #   - "persons"  -> real people (mdm_person; now also residents/homeowners)
        # Legacy aliases kept for backward compat (old clients still send these):
        #   'contacts'/'officials'/'contact' -> 'leaders'
        #   'people'/'person'                -> 'persons'
        _TYPE_ALIASES = {
            'contacts': 'leaders',
            'contact': 'leaders',
            'officials': 'leaders',
            'leader': 'leaders',
            'people': 'persons',
            'person': 'persons',
        }
        if types:
            requested_types = [
                _TYPE_ALIASES.get(t.strip(), t.strip())
                for t in types.split(',')
                if t.strip()
            ]
        else:
            requested_types = ['leaders', 'persons', 'meetings', 'organizations', 'causes', 'jurisdictions', 'bills', 'topics', 'decisions', 'questions', 'documents', 'meeting_documents', 'grants', 'grant_opportunities', 'news', 'newsletters', 'public_help', 'events']

        # Scope cut: drop the non-government "persons" category (mdm_person) unless
        # explicitly re-enabled. Stripping it here (rather than per-task) means
        # neither search_persons_pg nor count_persons runs, so the heavy mdm_person
        # graph is never touched. 'people'/'person' aliases already normalized to
        # 'persons' above, so they're covered too. See PERSONS_SEARCH_ENABLED.
        unserved_types: set[str] = set()
        if not PERSONS_SEARCH_ENABLED:
            if types and 'persons' in requested_types:
                unserved_types.add('persons')
            requested_types = [t for t in requested_types if t != 'persons']

        # #4268: a type with no date can't answer "since June", so it is left out rather than shown whole.
        if dates:
            requested_types = [t for t in requested_types if t in DATED_TYPES]

        # Organization sub-types (#1221): whitelisted vocabulary, 400 on unknown
        # (same convention as an unknown cause_id).
        try:
            org_types = search_postgres.parse_org_types(org_type)
        except ValueError as bad:
            raise HTTPException(status_code=400, detail=f"unknown org_type {bad}")
        facet_set = {f.strip().lower() for f in (facets or '').split(',') if f.strip()}
        unknown_facets = facet_set - {'org_type'}
        if unknown_facets:
            raise HTTPException(status_code=400, detail=f"unknown facets {','.join(sorted(unknown_facets))}")
        want_org_type_facets = 'org_type' in facet_set and not ein

        # Advanced "Topic" / "Question" filters. Each narrows the result set to the
        # types it can honor, dropping the rest so the filter genuinely constrains
        # what is shown (mirrors how the org-only Cause filter scopes its effect):
        #   - topic_id  -> a named civic topic (civicsearch_topic): keyword-narrows
        #     decisions / meetings / topics. Resolved to an OR-tsquery once here.
        #   - question_id -> a policy question (policy_question): narrows decisions
        #     that instantiate it (via question_instance) + pins the questions tab.
        # When both are set the supported sets intersect to {decisions}.
        #   - cause_id  -> an EveryOrg cause (CAUSE_KEYWORDS): keyword-narrows the
        #     same decisions/meetings/topics set. A cause is just another keyword
        #     cluster, so it resolves to the SAME kind of OR-tsquery and rides the
        #     identical decision-FTS + transcript-content path (cause -> decision ->
        #     meeting, transcript fallback). topic & cause AND together when both set.
        topic_tsquery = None
        _facet_parts: List[str] = []
        if topic_id is not None:
            _tq = await resolve_topic_tsquery(topic_id)
            if _tq:
                _facet_parts.append(_tq)
        if cause_id:
            _facet_parts.append(require_cause_tsquery(cause_id))
        if _facet_parts:
            # Each facet is an OR-cluster; AND the facets so both narrow the result.
            topic_tsquery = " & ".join(f"({p})" for p in _facet_parts)
            _topic_types = {'decisions', 'meetings', 'events'} if dates else {'decisions', 'meetings', 'topics', 'public_help', 'events'}
            requested_types = [t for t in requested_types if t in _topic_types] or list(_topic_types)
        if question_id:
            _question_types = {'decisions'} if dates else {'decisions', 'questions'}
            requested_types = [t for t in requested_types if t in _question_types] or list(_question_types)

        # --- Natural-language place detection -------------------------------
        # A query like "atlanta georgia" / "tuscaloosa al" is a PLACE, not a
        # full-text term. Left as a query it matches rows whose *name* contains
        # those words (e.g. orgs literally named "...Atlanta Georgia..." that are
        # actually in Alpharetta/Columbus) instead of scoping to the city. When
        # the caller hasn't already set an explicit location filter, detect a
        # trailing US state + a real (DB-verified) leading city and promote them
        # to the state/city filters, searching the residual text (if any) within
        # that scope. Conservative — only fires on a verified city — so surnames
        # like "Jordan Washington" stay plain text. See detect_place_in_query.
        auto_detected_place = False
        # A name still being typed ("auburn, a", "nashville tn") is read by the places leg itself (#5568).
        if q and not state and not city and not jurisdiction_id and not name_starts:
            residual_q, detected_state, detected_city = await search_postgres.detect_place_in_query(q)
            if detected_state and detected_city:
                state = detected_state
                city = detected_city
                q = residual_q  # may be None -> the scope becomes a pure place browse
                auto_detected_place = True
                logger.info(f"📍 Auto-detected place in query -> state={state!r}, city={city!r}, residual_q={q!r}")

        # Parse jurisdiction levels if provided
        jurisdiction_levels_list = None
        if jurisdiction_levels:
            jurisdiction_levels_list = [level.strip() for level in jurisdiction_levels.split(',')]
        
        unserved_types.update(await _find_unserved_types(requested_types))
        active_types = [t for t in requested_types if t not in unserved_types]
        if unserved_types:
            logger.info(f"ℹ️ Unserved types skipped: {sorted(unserved_types)}")

        logger.info(f"📋 Requested types: {requested_types}, calculated offset: {offset}")
        
        all_results = []
        
        # Optimize for single-type browse mode (no query)
        # Let database handle pagination for efficiency
        use_db_pagination = not q and len(active_types) == 1
        
        if use_db_pagination:
            # Single-type browse: pass offset to DB for efficient pagination
            search_limit = limit
            search_offset = offset
        elif per_type:
            # Typeahead preview mode only displays `limit` items per type —
            # never over-fetch +100 rows per category.
            search_limit = limit
            search_offset = 0
        else:
            # Multi-type or search mode: fetch extra for mixing/sorting
            search_limit = offset + limit + 100
            search_offset = 0
        
        # Each requested type is an independent indexed PostgreSQL query. Run them
        # CONCURRENTLY (asyncio.gather) instead of sequentially: a multi-type search
        # used to await each type back-to-back, so their latencies *compounded* (5
        # types ~= sum of 5 query times). Concurrent dispatch makes the endpoint as
        # slow as its single slowest type, and isolates a slow/failing type so it
        # can't block the others. The pool (max_size=20) comfortably covers the
        # handful of in-flight per-type queries.
        # (label, coroutine) pairs — built only for requested types.
        search_tasks: List[tuple] = []

        # "persons" — real people from the MDM person master (mdm_person), fast
        # trigram name search. (Aliases 'people'/'person' already normalized above.)
        # A parallel data change is folding homeowners/residents into mdm_person, so
        # this category will include residents automatically — no API change needed.
        if 'persons' in requested_types:
            search_tasks.append(('persons', search_postgres.search_persons_pg(q, state, city=city, jurisdiction_id=jurisdiction_id, limit=search_limit, offset=search_offset)))

        # "leaders" — elected/appointed government officials (contact_official),
        # title-aware so a query like "Mayor" returns officials (result_type='leader').
        # This is now its OWN category, distinct from "persons". (Aliases
        # 'contacts'/'officials' already normalized to 'leaders' above.)
        if 'leaders' in requested_types:
            search_tasks.append(('leaders', search_postgres.search_officials_pg(q, state, city=city, limit=search_limit, offset=search_offset, county_fips=county_fips)))

        if 'meetings' in requested_types:
            search_tasks.append(('meetings', search_postgres.search_events_pg(q, state, city=city, limit=search_limit, offset=search_offset, topic_tsquery=topic_tsquery, county_fips=county_fips, sort=sort, body_type=body_type, dates=dates)))

        if 'organizations' in active_types:
            search_tasks.append(('organizations', search_postgres.search_organizations_pg(q, state, city, ntee_code, ein, jurisdiction_id=jurisdiction_id, limit=search_limit, offset=search_offset, sort=sort, county_fips=county_fips, org_types=org_types)))

        if 'bills' in requested_types:
            search_tasks.append(('bills', search_postgres.search_bills_pg(q, state, session, city=city, limit=search_limit, offset=search_offset, dates=dates)))

        if 'grants' in active_types:
            # Nonprofit grants (public.grant) — ILIKE over grantor/grantee/purpose,
            # ordered by amount DESC. Location filter is by GRANTOR geography
            # (jurisdiction_id via the org bridge, else state/city direct).
            # Graceful no-op if the mart is unbuilt.
            search_tasks.append(('grants', search_postgres.search_grants_pg(q, state, city=city, jurisdiction_id=jurisdiction_id, limit=search_limit, offset=search_offset)))

        if 'grant_opportunities' in requested_types:
            # Federal grant opportunities (public.grant_opportunity) — Grants.gov
            # open/forecasted funding ("what's available now"), DISTINCT from the
            # 990 'grants' bucket above. ILIKE over title/agency/number, ordered
            # open-first then soonest deadline. Graceful no-op if the mart is unbuilt.
            search_tasks.append(('grant_opportunities', search_postgres.search_grant_opportunities_pg(q, state, city=city, jurisdiction_id=jurisdiction_id, limit=search_limit, offset=search_offset)))

        if 'news' in requested_types:
            # News stories (public.news_story, name-gated; #1941). Title FTS with a <mark> headline; state/city scoped.
            search_tasks.append(('news', search_postgres.search_news_pg(q, state, city=city, limit=search_limit, offset=search_offset, dates=dates)))

        if 'newsletters' in requested_types:
            # Past Our Town Weekly editions (public.weekly_edition_item text index; #4415), one result per place and week.
            search_tasks.append(('newsletters', search_postgres.search_newsletters_pg(q, state, city=city, limit=search_limit, offset=search_offset, dates=dates)))

        # Shelters, food, health care and benefit offices, and upcoming events (#5252). An address a shelter keeps
        # private is never read (search_help_events).
        help_scope = dict(city=city, jurisdiction_id=jurisdiction_id, county_fips=county_fips, topic_tsquery=topic_tsquery)
        if 'public_help' in active_types:
            search_tasks.append(('public_help', search_help_events.search_help_pg(q, state, limit=search_limit, offset=search_offset, **help_scope)))

        if 'events' in active_types:
            search_tasks.append(('events', search_help_events.search_events_listing_pg(q, state, dates=dates, sort=sort, limit=search_limit, offset=search_offset, **help_scope)))

        if 'topics' in requested_types:
            search_tasks.append(('topics', search_postgres.search_topics_pg(q, state, ntee_code, city=city, limit=search_limit, offset=search_offset, topic_tsquery=topic_tsquery)))

        if 'decisions' in requested_types:
            search_tasks.append(('decisions', search_postgres.search_decisions_pg(q, state, city=city, sort=sort, limit=search_limit, offset=search_offset, question_id=question_id, topic_tsquery=topic_tsquery, county_fips=county_fips, dates=dates)))

        if 'questions' in requested_types:
            # Cross-jurisdiction policy-question registry (public.policy_question):
            # canonical_text ILIKE on a query, curated featured rows first on browse.
            # National registry (no geography), so state/city filters don't apply.
            search_tasks.append(('questions', search_postgres.search_questions_pg(q, limit=search_limit, offset=search_offset, question_id=question_id)))

        if 'documents' in requested_types:
            # Full-text search over meeting transcripts (public.event_documents)
            search_tasks.append(('documents', search_postgres.search_documents_pg(q, state, city=city, limit=search_limit, offset=search_offset, county_fips=county_fips, sort=sort, dates=dates)))

        if 'meeting_documents' in requested_types:
            # Full-text search over official meeting documents — agenda / minutes /
            # attachments (public.event_meeting_document), filterable by document_type.
            search_tasks.append(('meeting_documents', search_postgres.search_meeting_documents_pg(q, state, city=city, document_type=document_type, limit=search_limit, offset=search_offset, sort=sort, dates=dates)))

        if 'causes' in requested_types:
            # NTEE causes now come from public.tag (vocabulary='ntee'); the old
            # causes_ntee_codes.parquet feed was retired.
            search_tasks.append(('causes', search_postgres.search_causes_pg(q, limit=search_limit, offset=search_offset)))

        if 'jurisdictions' in requested_types:
            place_filters = dict(
                geoid=geoid,
                district_functions=[f.strip() for f in district_function.split(',')] if district_function else None,
                district_county_id=district_county,
                min_population=min_population,
                has_website=has_website,
                name_starts=name_starts,
            )
            # #5568: a ZIP code finds its places, from the same rows as /lookup/zip. An unknown ZIP finds none.
            typed_zip = _typed_zip(q)
            if typed_zip:
                place_filters.update(zip_code=typed_zip, place_ids=await zip_place_ids(typed_zip))
            search_tasks.append(('jurisdictions', search_postgres.search_jurisdictions_pg(
                q, state, city, jurisdiction_levels_list, limit=search_limit, offset=search_offset, **place_filters,
            )))

        is_filtered = bool(q) or bool(state) or bool(city) or bool(jurisdiction_id) or bool(county_fips and county_fips.strip())

        # Build the per-type COUNT tasks BEFORE awaiting search_tasks so both
        # fan-outs execute concurrently. Running them back-to-back doubled the
        # worst-case wall time to 2 * SUBSEARCH_TIMEOUT_S (~20s+), tripping the
        # client's 20s abort window whenever both phases had a slow leg (#2124).
        count_tasks: List[tuple] = []
        org_type_totals: Optional[Dict[str, int]] = None
        organizations_total: Optional[int] = None

        if not q and len(active_types) == 1 and 'organizations' in active_types and not want_org_type_facets:
            # Single-type org browse without facets: accurate count (when
            # want_org_type_facets is True, count_organization_types already
            # computes the exact selected total, avoiding a duplicate scan of
            # the 4.2M-row mdm_organization table).
            count_tasks.append(('organizations', count_organizations(
                state=state, ntee_code=ntee_code, query=q, city=city, county_fips=county_fips,
                org_types=org_types, jurisdiction_id=jurisdiction_id,
            )))

        # Organization sub-type facets (#1221), on request: real per-sub-type counts
        # for this query/place scope, plus the exact org total for the selected
        # sub-types (replaces the capped fetched-length estimate). Time-boxed inside
        # count_organization_types; None (timeout) omits the facet.
        if want_org_type_facets and 'organizations' in active_types:
            count_tasks.append(('__org_type_facets', count_organization_types(
                state=state, ntee_code=ntee_code, query=q, city=city,
                county_fips=county_fips, jurisdiction_id=jurisdiction_id, org_types=org_types,
            )))

        # Accurate per-type counts for the paginated people categories whenever
        # the result set is filtered (query and/or location scope). Leaders is also
        # counted unscoped in counts_only mode (#5884) for the search panel chips.
        if (is_filtered or counts_only) and 'leaders' in requested_types:
            count_tasks.append(('leaders', count_leaders(query=q, state=state, city=city, county_fips=county_fips)))
        if is_filtered and 'persons' in requested_types:
            count_tasks.append(('persons', count_persons(
                query=q, state=state, city=city, jurisdiction_id=jurisdiction_id
            )))

        # #4145: the Places page asks for jurisdictions alone and pages through them, so it needs the real total. So do the
        # counts beside each kind of result (#5568). A mixed list doesn't run it (one query fewer per search, #4139).
        if 'jurisdictions' in requested_types and (counts_only or requested_types == ['jurisdictions']):
            count_tasks.append(('jurisdictions', count_jurisdictions(
                query=q, state=state, city=city, jurisdiction_levels=jurisdiction_levels_list, **place_filters,
            )))

        if 'meetings' in requested_types:
            count_tasks.append(('meetings', count_events(
                query=q, state=state, city=city, topic_tsquery=topic_tsquery, county_fips=county_fips,
                body_type=body_type, dates=dates,
            )))

        if 'decisions' in requested_types:
            count_tasks.append(('decisions', count_decisions(
                query=q, state=state, city=city, question_id=question_id, topic_tsquery=topic_tsquery, county_fips=county_fips,
                dates=dates,
            )))

        if 'bills' in requested_types:
            count_tasks.append(('bills', count_bills(query=q, state=state, city=city, dates=dates)))
        if 'documents' in requested_types:
            count_tasks.append(('documents', count_documents(query=q, state=state, city=city, county_fips=county_fips, dates=dates)))

        if 'meeting_documents' in requested_types:
            count_tasks.append(('meeting_documents', count_meeting_documents(query=q, state=state, city=city, document_type=document_type, dates=dates)))

        if 'topics' in requested_types:
            count_tasks.append(('topics', count_topics(
                query=q, state=state, city=city, topic_tsquery=topic_tsquery
            )))

        if 'causes' in requested_types:
            count_tasks.append(('causes', count_causes(query=q)))

        if 'questions' in requested_types:
            count_tasks.append(('questions', count_questions(query=q, question_id=question_id)))

        if 'grant_opportunities' in requested_types:
            count_tasks.append(('grant_opportunities', count_grant_opportunities(query=q)))

        if 'news' in requested_types:
            count_tasks.append(('news', count_news(query=q, state=state, city=city, dates=dates)))

        if 'newsletters' in requested_types:
            count_tasks.append(('newsletters', count_newsletters(query=q, state=state, city=city, dates=dates)))

        if 'public_help' in active_types:
            count_tasks.append(('public_help', count_public_help(query=q, state=state, **help_scope)))

        if 'events' in active_types:
            count_tasks.append(('events', count_event_listings(query=q, state=state, dates=dates, **help_scope)))

        # Grants: public.grant is ~6.7M rows with NO full-text index, so an
        # UNSCOPED count is a ~10s seq-scan. Only run when location-scoped.
        if 'grants' in active_types and (state or city or jurisdiction_id):
            count_tasks.append(('grants', count_grants(
                query=q, state=state, city=city, jurisdiction_id=jurisdiction_id
            )))

        if counts_only:
            # #1225: the picker needs only the counts; the row legs (meetings, documents) are the slow part on a common
            # word. Close the unawaited coroutines so they are dropped cleanly.
            for _, coro in search_tasks:
                coro.close()
            search_tasks = []
        if per_type and not counts_only:
            # Typeahead previews do not display total counts; skipping count_*
            # queries avoids competing for DB pool slots and cuts preview latency.
            for _, coro in count_tasks:
                coro.close()
            count_tasks = []
        labels = [label for label, _ in search_tasks]
        count_keys = [key for key, _ in count_tasks]

        async def _run_searches() -> list:
            if not search_tasks:
                return []
            with tracer.start_as_current_span(
                "search.dispatch", kind=SpanKind.INTERNAL
            ) as dispatch_span:
                dispatch_span.set_attribute("search.types", ",".join(labels))
                dispatch_span.set_attribute("search.type_count", len(labels))
                dispatch_span.set_attribute(
                    "search.q.length", len(q.strip()) if q else 0
                )
                dispatch_span.set_attribute("search.has_query", bool(q and q.strip()))
                dispatch_span.set_attribute("search.has_state", bool(state))
                dispatch_span.set_attribute("search.has_county", bool(county_fips and county_fips.strip()))
                return await asyncio.gather(
                    *(
                        _traced_subsearch(label, coro, q=q, state=state)
                        for label, coro in search_tasks
                    ),
                    return_exceptions=True,
                )

        async def _run_counts() -> list:
            if not count_tasks:
                return []
            with tracer.start_as_current_span(
                "search.counts", kind=SpanKind.INTERNAL
            ) as count_span:
                count_span.set_attribute("search.count_types", ",".join(count_keys))
                count_span.set_attribute("search.count_type_count", len(count_keys))
                return await asyncio.gather(
                    *(
                        asyncio.wait_for(coro, timeout=SUBSEARCH_TIMEOUT_S)
                        for _, coro in count_tasks
                    ),
                    return_exceptions=True,
                )

        gathered, counted = await asyncio.gather(_run_searches(), _run_counts())

        failed_searches: set[str] = set()
        # #4162: the types whose LIST timed out, so the page can say "took too long, try again", not "no results".
        timed_out_types: set[str] = set()
        for label, outcome in zip(labels, gathered):
            if isinstance(outcome, Exception):
                failed_searches.add(label)
                if isinstance(outcome, (asyncio.TimeoutError, TimeoutError)):
                    timed_out_types.add(label)
                logger.error(f"❌ {label} search failed: {_format_exc(outcome, timeout_s=SUBSEARCH_TIMEOUT_S)}")
                continue
            await ensure_officials()
            converted = [convert_pg_result(r) for r in outcome]
            logger.info(f"🔎 {label} search returned {len(converted)} results")
            all_results.extend(converted)

        # Sort all results by score, except under a date sort (#1009): each type's query already ordered its rows
        # by date, and the score (e.g. analyzed meetings 1.0, others 0.5) would undo that.
        if not search_postgres.date_sort_direction(sort):
            all_results.sort(key=lambda x: x.score, reverse=True)
        
        logger.info(f"📊 Total combined results: {len(all_results)}, applying pagination (offset={offset}, limit={limit})")
        
        # Apply pagination
        if use_db_pagination:
            # DB already paginated - use all results
            paginated_results = all_results
        elif per_type:
            # Balanced preview mode: keep up to `limit` results per result_type
            # so a single high-scoring category never crowds out others.
            per_type_counts: Dict[str, int] = {}
            paginated_results = []
            for r in all_results:
                seen = per_type_counts.get(r.result_type, 0)
                if seen < limit:
                    paginated_results.append(r)
                    per_type_counts[r.result_type] = seen + 1
        else:
            # Paginate in-memory from combined results
            paginated_results = all_results[offset:offset + limit]
        
        logger.info(f"✂️ Paginated results: {len(paginated_results)} items")
        
        # Group by type for response.
        # Two DISTINCT people categories now:
        #   - 'leaders'  <- result_type 'leader'  (government officials)
        #   - 'persons'  <- result_type 'person'  (real people / residents)
        # The old combined 'person'/'contacts' grouping is removed.
        grouped_results = {
            'leaders': [r.to_dict() for r in paginated_results if r.result_type == 'leader'],
            'persons': [r.to_dict() for r in paginated_results if r.result_type == 'person'],
            'meetings': [r.to_dict() for r in paginated_results if r.result_type == 'meeting'],
            'organizations': [r.to_dict() for r in paginated_results if r.result_type == 'organization'],
            'bills': [r.to_dict() for r in paginated_results if r.result_type == 'bill'],
            'topics': [r.to_dict() for r in paginated_results if r.result_type == 'topic'],
            'decisions': [r.to_dict() for r in paginated_results if r.result_type == 'decision'],
            'questions': [r.to_dict() for r in paginated_results if r.result_type == 'question'],
            'causes': [r.to_dict() for r in paginated_results if r.result_type == 'cause'],
            'jurisdictions': [r.to_dict() for r in paginated_results if r.result_type == 'jurisdiction'],
            'documents': [r.to_dict() for r in paginated_results if r.result_type == 'document'],
            'meeting_documents': [r.to_dict() for r in paginated_results if r.result_type == 'meeting_document'],
            'grants': [r.to_dict() for r in paginated_results if r.result_type == 'grant'],
            'grant_opportunities': [r.to_dict() for r in paginated_results if r.result_type == 'grant_opportunity'],
            'news': [r.to_dict() for r in paginated_results if r.result_type == 'news'],
            'newsletters': [r.to_dict() for r in paginated_results if r.result_type == 'newsletter'],
            'public_help': [r.to_dict() for r in paginated_results if r.result_type == 'public_help'],
            'events': [r.to_dict() for r in paginated_results if r.result_type == 'event'],
        }

        logger.info(f"📦 Grouped results - leaders:{len(grouped_results['leaders'])}, persons:{len(grouped_results['persons'])}, meetings:{len(grouped_results['meetings'])}, organizations:{len(grouped_results['organizations'])}, bills:{len(grouped_results['bills'])}, topics:{len(grouped_results['topics'])}, decisions:{len(grouped_results['decisions'])}, causes:{len(grouped_results['causes'])}, jurisdictions:{len(grouped_results['jurisdictions'])}, grants:{len(grouped_results['grants'])}, grant_opportunities:{len(grouped_results['grant_opportunities'])}")

        # Calculate total results per type (from all_results before pagination).
        # leaders and persons each report their OWN total.
        type_totals = {
            'leaders': len([r for r in all_results if r.result_type == 'leader']),
            'persons': len([r for r in all_results if r.result_type == 'person']),
            'meetings': len([r for r in all_results if r.result_type == 'meeting']),
            'organizations': len([r for r in all_results if r.result_type == 'organization']),
            'bills': len([r for r in all_results if r.result_type == 'bill']),
            'topics': len([r for r in all_results if r.result_type == 'topic']),
            'decisions': len([r for r in all_results if r.result_type == 'decision']),
            'questions': len([r for r in all_results if r.result_type == 'question']),
            'causes': len([r for r in all_results if r.result_type == 'cause']),
            'jurisdictions': len([r for r in all_results if r.result_type == 'jurisdiction']),
            'documents': len([r for r in all_results if r.result_type == 'document']),
            'meeting_documents': len([r for r in all_results if r.result_type == 'meeting_document']),
            'grants': len([r for r in all_results if r.result_type == 'grant']),
            'grant_opportunities': len([r for r in all_results if r.result_type == 'grant_opportunity']),
            'news': len([r for r in all_results if r.result_type == 'news']),
            'newsletters': len([r for r in all_results if r.result_type == 'newsletter']),
            'public_help': len([r for r in all_results if r.result_type == 'public_help']),
            'events': len([r for r in all_results if r.result_type == 'event']),
        }

        counted_ok: set[str] = set()
        failed_counts = False
        late_org_count = False
        for key, outcome in zip(count_keys, counted):
            if isinstance(outcome, Exception):
                # A table this site doesn't publish is no failure: the total is left out, and the answer can be kept (#5992).
                failed_counts = failed_counts or not isinstance(outcome, asyncpg.UndefinedTableError)
                logger.error(f"❌ {key} count failed: {_format_exc(outcome, timeout_s=SUBSEARCH_TIMEOUT_S)}")
                if key == '__org_type_facets':
                    type_totals.pop('organizations', None)
                else:
                    # Omit the key rather than reporting a capped/zero fallback
                    # — a missing key in type_totals means unavailable (#2124).
                    type_totals.pop(key, None)
                continue
            if key == '__org_type_facets':
                if outcome:
                    org_type_totals = {k: v for k, v in outcome.items() if k != 'selected'}
                    organizations_total = outcome['selected']
                    type_totals['organizations'] = (
                        organizations_total if not q
                        else min(organizations_total, search_postgres.ORG_CANDIDATE_CAP)
                    )
                    counted_ok.add('organizations')
                else:
                    # The count was late. A full fetch is as long as its limit, whatever the real number: leave the total
                    # out rather than show 120 beside a list of thousands, and don't keep the answer (#5568).
                    late_org_count = True
                    if 'organizations' in failed_searches or limit == 1 or type_totals['organizations'] >= search_limit:
                        type_totals.pop('organizations', None)
                continue
            type_totals[key] = outcome
            counted_ok.add(key)

        # If a search leg failed/timed out and no count leg succeeded for it,
        # omit its key from type_totals so callers see "unavailable" instead of
        # a fabricated 0 (#2124).
        for label in failed_searches:
            if label not in counted_ok:
                type_totals.pop(label, None)
        # #4330: a type not served on this site (missing table or disabled) is
        # omitted from type_totals so callers never read it as 0 results.
        for label in unserved_types:
            type_totals.pop(label, None)
        # Never report the over-fetched buffer length (limit + 100) as a real grants count
        # when no count_grants query ran (no place filter).
        if 'grants' in type_totals and 'grants' not in counted_ok and not use_db_pagination:
            type_totals.pop('grants', None)
        # #4139: an answer missing a leg (failed or timed out) is served but never kept in the search cache.
        if failed_searches or late_org_count or failed_counts:
            search_cache.mark_degraded()

        if counts_only:
            # #1225: no rows were fetched, so a type without its own count query has no honest total: omit it.
            type_totals = {k: v for k, v in type_totals.items() if k in counted_ok}

        # NOTE: the per-type counts are dispatched once, concurrently, in the
        # count_tasks gather above. There is intentionally NO sequential per-type
        # `await count_*()` block here: an earlier refactor (#154) moved these
        # counts into the concurrent gather but left a duplicate sequential block
        # behind, so every count ran twice — and the sequential copies dropped the
        # topic_tsquery / question_id filters, silently overwriting the correct
        # concurrent results with unfiltered ones. Add any new count to
        # count_tasks above, not here.

        # Derive the grand total from the (now partly-accurate) per-type totals
        # rather than the fetched-list length, so total_pages/has_next reflect
        # the real match count for leaders/persons/organizations.
        total_results = sum(type_totals.values())

        total_pages = (total_results + limit - 1) // limit  # Ceiling division

        # When the search was broadened to a county, resolve its display name once
        # (cached) so the frontend can render the scope label ("· Tuscaloosa County")
        # straight from the response rather than its own lib map. None otherwise.
        county_name = None
        if county_fips and county_fips.strip():
            county_name = await search_postgres.resolve_county_name(county_fips)

        # #4141: a query that matches nothing as typed, in any type, is almost always a misspelling ("walt madddox").
        # Re-run the whole search once under the nearest real spelling, so every type (and the picker's counts,
        # which make the same call with counts_only) answers for the same words. A query with any match as typed
        # is never changed, and a search with a failed leg is not retried (its zero is "unavailable", not "none").
        if (
            q and q.strip()
            and offset == 0
            and not _SPELL_RETRY.get()
            and active_types
            and not failed_searches
            and not failed_counts
            and _as_typed_total(type_totals, all_results) == 0
        ):
            suggestion = await search_postgres.suggest_corrected_query(q)
            if suggestion and suggestion.strip().lower() != q.strip().lower():
                logger.info(f"🔤 search spelling retry: {q!r} -> {suggestion!r}")
                token = _SPELL_RETRY.set(True)
                try:
                    retry_args = {**_call_args, "q": suggestion}
                    if auto_detected_place:
                        # The place words were already promoted to filters; keep them, and correct only the rest.
                        retry_args.update(state=state, city=city)
                    retried = await unified_search(**retry_args)
                finally:
                    _SPELL_RETRY.reset(token)
                if isinstance(retried, dict) and retried.get("total_results", 0) > 0:
                    # The retry's answer is the object the search cache keeps for the
                    # corrected spelling (#4139). Write the correction fields on a copy
                    # so a later search for those words is not marked corrected (#4184).
                    shown = dict(retried)
                    shown["corrected_query"] = retried.get("query") or suggestion
                    shown["corrected_from"] = _call_args.get("q")
                    return shown

        response_data = {
            "query": q or "",
            # #4141: the spelling actually searched when the typed one matched nothing (null otherwise).
            "corrected_query": None,
            "corrected_from": None,
            "total_results": total_results,
            "type_totals": type_totals,  # Add per-type totals
            # #4162: types asked for whose list timed out (their rows are missing, not zero). Empty when none did.
            "timed_out_types": sorted(timed_out_types),
            # #4330: requested types not served on this site yet (missing table or disabled); never 0.
            "unserved_types": sorted(unserved_types),
            "results": grouped_results,
            "pagination": {
                "page": page if offset == 0 or offset == (page - 1) * limit else (offset // limit) + 1,
                "limit": limit,
                "offset": offset,
                "total_pages": total_pages,
                "has_next": offset + limit < total_results,
                "has_prev": offset > 0
            },
            "filters": {
                "state": state,
                "city": city,
                "county_fips": county_fips,
                "county_name": county_name,
                "jurisdiction_id": jurisdiction_id,
                # #2927: the county a district list is narrowed to, named from the matched districts (null if none).
                "district_county": district_county,
                "district_county_name": next(
                    (
                        (j.get("metadata") or {}).get("county")
                        for j in grouped_results["jurisdictions"]
                        if (j.get("metadata") or {}).get("county")
                    ),
                    None,
                ) if district_county else None,
                # #4145: jurisdictions only; null when the filter is off.
                "min_population": min_population or None,
                "has_website": has_website or None,
                "ntee_code": ntee_code,
                "org_type": org_types,
                "topic_id": topic_id,
                "cause_id": cause_id,
                "question_id": question_id,
                "types": requested_types,
                "sort": sort,
                # #4268: the range in force; null when that end is open.
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
                # True when state/city were parsed out of a "<city> <state>"
                # query (e.g. "atlanta georgia") rather than passed explicitly,
                # so the frontend can show the scope label + sync the URL.
                "auto_detected_place": auto_detected_place
            }
        }
        
        if org_type_totals is not None:
            response_data["org_type_totals"] = org_type_totals
            response_data["organizations_total"] = organizations_total

        # #4366: when a quoted exact-name search finds no mentions in meetings/transcripts,
        # tell the reader how many meetings (transcripts) were searched (1-hour cached count).
        if (
            search_postgres.is_phrase_query(q)
            and total_results == 0
            and not timed_out_types
            and ("meetings" in requested_types or "documents" in requested_types)
        ):
            try:
                searched_n = await asyncio.wait_for(
                    count_documents(query=None, state=state, city=city, county_fips=county_fips, dates=dates),
                    timeout=SUBSEARCH_TIMEOUT_S,
                )
                if isinstance(searched_n, int) and searched_n > 0:
                    response_data["meetings_searched"] = searched_n
            except Exception as exc:  # noqa: BLE001 — optional zero-result context
                logger.warning(f"meetings_searched count skipped: {_format_exc(exc, timeout_s=SUBSEARCH_TIMEOUT_S)}")

        logger.info(f"✅ Search complete - returning {total_results} total results, {len(paginated_results)} on this page")
        return response_data

    except HTTPException:
        # Validation errors (unknown org_type / facets / cause_id) keep their 4xx.
        raise
    except Exception as e:
        logger.error(f"❌ Search error: {type(e).__name__}: {e}")
        logger.exception("Full traceback:")
        
        # Parse error into structured response
        error_detail = parse_error(e, context={
            "query": q,
            "state": state,
            "types": types,
            "data_type": "search"
        })
        
        return JSONResponse(
            status_code=500,
            content=error_detail.model_dump()
        )


@router.get("/search/special-district-functions")
async def special_district_functions(
    state: Optional[str] = Query(None, description="2-letter state code; omit for the whole country"),
):
    """Special-district functions with real district counts, for the Special Districts filter (#2873).

    Each row: code (Census function code), name, districts (active districts) and tracked (districts we track,
    #2874). Read from public.special_districts.
    """
    norm_state = search_postgres.normalize_state_input(state) if state else None
    sql = """
        SELECT district_function_code AS code, district_function AS name,
               count(*)::int AS districts, count(*) FILTER (WHERE is_tracked)::int AS tracked
        FROM special_districts
        WHERE district_function_code IS NOT NULL AND ($1::text IS NULL OR state_code = $1)
        GROUP BY 1, 2
        ORDER BY tracked DESC, districts DESC
    """
    pool = await search_postgres.get_db_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, norm_state.upper() if norm_state else None)
    return {"state": norm_state.upper() if norm_state else None, "functions": [dict(r) for r in rows]}


@router.get("/search/suggest")
async def search_suggestions(
    q: str = Query(..., min_length=1, description="Partial search query"),
    limit: int = Query(5, ge=1, le=20, description="Maximum suggestions")
):
    """
    Get search suggestions/autocomplete
    
    Returns quick suggestions as user types
    """
    try:
        suggestions = []
        
        # Common search terms
        common_terms = [
            "dental health", "oral health", "affordable housing", "public transit",
            "school funding", "budget", "water quality", "parks", "zoning",
            "police", "fire department", "mental health", "food assistance",
            "senior services", "youth programs", "employment", "job training"
        ]
        
        # Filter suggestions
        q_lower = q.lower()
        suggestions = [term for term in common_terms if q_lower in term.lower()]
        
        return {
            "query": q,
            "suggestions": suggestions[:limit]
        }
    
    except Exception as e:
        logger.error(f"Suggestion error: {e}")
        
        # Parse error into structured response
        error_detail = parse_error(e, context={
            "query": q,
            "data_type": "suggestions"
        })
        
        return JSONResponse(
            status_code=500,
            content=error_detail.model_dump()
        )


# --- Datamuse cached query completions & related terms ----------------------
# Uses Datamuse API (free tier up to 100k req/day; API key required starting
# 2027-02-01 — see web_docs/docs/data-sources/citations.md).
_DATAMUSE_CACHE: Dict[str, tuple[datetime, Dict[str, Any]]] = {}
_DATAMUSE_TTL_S = 24 * 3600
_DATAMUSE_NEG_TTL_S = 300
_DATAMUSE_API_KEY = os.getenv("DATAMUSE_API_KEY", "").strip()


def _clean_datamuse_terms(items: Any, q_lower: str, max_items: int) -> List[str]:
    """Filter Datamuse word entries to short, clean, non-duplicate phrases."""
    out: List[str] = []
    seen = {q_lower}
    if not isinstance(items, list):
        return out
    for item in items:
        word = (item.get("word") if isinstance(item, dict) else "") or ""
        w = word.strip().lower()
        if not w or w in seen:
            continue
        # Drop overly long encyclopedia-style titles (e.g. "affordable housing in canada")
        if len(w.split()) > 4 or " in " in w:
            continue
        seen.add(w)
        out.append(w)
        if len(out) >= max_items:
            break
    return out


def _fetch_datamuse_sync(q: str, max_items: int) -> Dict[str, Any]:
    """Blocking Datamuse HTTP fetch running /sug and /words concurrently with tight timeout."""
    from concurrent.futures import ThreadPoolExecutor

    base_params: Dict[str, Any] = {}
    if _DATAMUSE_API_KEY:
        base_params["k"] = _DATAMUSE_API_KEY
    headers = {"User-Agent": "open-navigator (CommunityOne)"}

    def _get(url: str, params: Dict[str, Any]) -> Any:
        resp = requests.get(url, params=params, headers=headers, timeout=1.5)
        resp.raise_for_status()
        return resp.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        sug_fut = pool.submit(
            _get,
            "https://api.datamuse.com/sug",
            {**base_params, "s": q, "max": max_items + 3},
        )
        ml_fut = pool.submit(
            _get,
            "https://api.datamuse.com/words",
            {**base_params, "ml": q, "max": max_items + 6},
        )
        sug_json = sug_fut.result()
        ml_json = ml_fut.result()
    q_lower = q.lower()
    suggestions = _clean_datamuse_terms(sug_json, q_lower, max_items)
    related = _clean_datamuse_terms(ml_json, q_lower, max_items)
    # Remove any term already shown in suggestions
    sug_set = set(suggestions)
    related = [w for w in related if w not in sug_set][:max_items]
    return {
        "query": q,
        "suggestions": suggestions,
        "related": related,
        "source": "datamuse",
    }


@router.get("/search/related")
async def search_related_terms(
    q: str = Query(..., min_length=2, max_length=120, description="Query to complete or expand with related terms"),
    max: int = Query(5, ge=1, le=8, description="Maximum terms per list"),
):
    """Cached completions and related-term chips powered by Datamuse API.

    Fails open to empty lists with ``source: "unavailable"`` on timeout or network error
    so search UI is never blocked. Credit: Powered by Datamuse API (see citations.md).
    """
    cleaned = q.replace('"', "").strip()
    if len(cleaned) < 2:
        return {"query": cleaned, "suggestions": [], "related": [], "source": "unavailable"}
    cache_key = f"{cleaned.lower()}|{max}"
    now = datetime.now()
    cached = _DATAMUSE_CACHE.get(cache_key)
    if cached is not None:
        ts, payload = cached
        ttl = _DATAMUSE_TTL_S if payload.get("source") == "datamuse" else _DATAMUSE_NEG_TTL_S
        if (now - ts).total_seconds() < ttl:
            return payload
    try:
        payload = await asyncio.to_thread(_fetch_datamuse_sync, cleaned, max)
    except Exception as exc:
        logger.debug(f"Datamuse related lookup unavailable for {cleaned!r}: {_format_exc(exc)}")
        payload = {"query": cleaned, "suggestions": [], "related": [], "source": "unavailable"}
    if len(_DATAMUSE_CACHE) > 2000:
        _DATAMUSE_CACHE.clear()
    _DATAMUSE_CACHE[cache_key] = (now, payload)
    return payload
