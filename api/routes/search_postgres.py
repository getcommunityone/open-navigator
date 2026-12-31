"""
PostgreSQL-based search functions
Uses indexed search tables for fast queries (10-100x faster than parquet)
"""
from typing import Any, Dict, Optional, List, Sequence, Tuple
from urllib.parse import quote
from loguru import logger
import asyncio
import asyncpg
from bisect import bisect_right
import csv
from functools import lru_cache
import json
import os
from pathlib import Path
import re
from datetime import date, datetime
from dataclasses import dataclass
from api.utils.formatters import format_organization_id, format_role_type, format_title
from api.database import asyncpg_user_transaction, create_serving_pool  # noqa: F401
from api.search_topics import matching_topics


def _internal_meeting_url(video_id: Optional[str], video_url: Optional[str] = None) -> str:
    """Return our in-app meeting detail page URL instead of sending readers off-site (#4948)."""
    vid = str(video_id).strip() if video_id else ''
    if vid.startswith('openpublica:'):
        op_id = vid[len('openpublica:'):]
        if op_id:
            return f"/meetings/openpublica/{quote(op_id, safe='')}"
    if vid:
        return f"/meetings/video/{quote(vid, safe=':')}"
    return video_url or ''

# Database configuration
# Priority: NEON_DATABASE_URL_DEV (local) > NEON_DATABASE_URL (production)
NEON_DATABASE_URL_DEV = os.getenv('NEON_DATABASE_URL_DEV')
NEON_DATABASE_URL = os.getenv('NEON_DATABASE_URL')

# Use dev database for local development, production database for deployed environments
DATABASE_URL = NEON_DATABASE_URL_DEV or NEON_DATABASE_URL

# Person search (mdm_person ~13.8M rows): cap how many ILIKE-matched candidates
# we rank/dedup so a broad substring (e.g. '%jo%' ~ 900k rows) can't stall the
# query. Selective name queries return far fewer than this and are unaffected.
PERSON_CANDIDATE_CAP = 3000

# Organization search (mdm_organization 4.2M JOIN nonprofit satellite 3.6M):
# - Browse/name sorts order by org_name_norm (btree-indexed) instead of org_name,
#   so the first page is an index scan, not a 3.6M-row sort (~6s -> instant).
# - For a text query, ts_rank over the full match set is fatal: a common word like
#   "school" matches ~530k orgs and even COUNTing them takes ~5s. Cap the FTS
#   candidate scan (the GIN index fills the cap and stops), then rank/sort only
#   those — selective queries return far fewer and rank exactly as before.
ORG_CANDIDATE_CAP = 2000

# Organization sub-types the search can return (#1221). The golden org master
# (mdm_organization) carries a canonical org_type; only the nonprofit rows have the
# mdm_organization_nonprofit satellite, so org search LEFT JOINs it. 'other' is
# deliberately NOT searchable: its sampled rows are private family / living trusts
# from property records, i.e. private persons (AGENTS.md privacy rules).
SEARCHABLE_ORG_TYPES: tuple = (
    'nonprofit', 'church', 'government', 'business', 'company',
    'healthcare', 'education', 'political',
)

# Public sub-type vocabulary (?org_type=) -> a static SQL predicate. `{m}` / `{s}`
# are the alias prefixes for the org master and the nonprofit satellite. Values
# are whitelisted, so the predicates carry no user input.
ORG_TYPE_PREDICATES: Dict[str, str] = {
    'nonprofit': "{m}org_type = 'nonprofit'",
    # IRS BMF foundation_code 02/03/04 = private (operating / non-operating) foundations.
    'foundation': "{s}foundation_code IN ('02','03','04')",
    'church': "{m}org_type = 'church'",
    'government': "{m}org_type = 'government'",
    'company': "{m}org_type IN ('business','company')",
    'healthcare': "{m}org_type = 'healthcare'",
    'education': "{m}org_type = 'education'",
    'political': "{m}org_type = 'political'",
}

# Description fallback for an org with no 990 mission / NTEE label.
ORG_TYPE_LABELS: Dict[str, str] = {
    'nonprofit': 'Nonprofit organization',
    'church': 'Place of worship',
    'government': 'Government body',
    'business': 'Business',
    'company': 'Company',
    'healthcare': 'Healthcare organization',
    'education': 'School or education organization',
    'political': 'Political organization',
}


# Sub-types with few rows (≤ ~8k of 4.1M). Browsing one in name order lets the
# planner walk the org_name_norm index and filter almost every row (~6s); for
# these the search fences the candidate set (OFFSET 0) so Postgres filters first
# and sorts the handful of matches (~0.4s). Common types (nonprofit, church,
# government, foundation) hit a match every few index rows and keep the index walk.
RARE_ORG_TYPES = frozenset({'company', 'healthcare', 'education', 'political'})


def parse_org_types(raw: Optional[str]) -> List[str]:
    """Parse ``?org_type=`` (comma list) into known sub-types, de-duplicated.

    Raises ValueError carrying the first unknown value. None/empty means "every
    searchable org type" and returns [].
    """
    if not raw:
        return []
    out: List[str] = []
    for part in raw.split(','):
        v = part.strip().lower()
        if not v:
            continue
        if v not in ORG_TYPE_PREDICATES:
            raise ValueError(v)
        if v not in out:
            out.append(v)
    return out


def org_type_where(org_types: Optional[List[str]] = None, m: str = 'm.', s: str = 's.') -> str:
    """SQL predicate: searchable org types only, narrowed to ``org_types`` (OR'd).

    Always excludes non-searchable types (e.g. 'other'). ``m``/``s`` are the alias
    prefixes for mdm_organization and mdm_organization_nonprofit ('' for bare names).
    """
    base = f"{m}org_type IN ({', '.join(repr(t) for t in SEARCHABLE_ORG_TYPES)})"
    if not org_types:
        return base
    picked = " OR ".join(ORG_TYPE_PREDICATES[t].format(m=m, s=s) for t in org_types)
    return f"{base} AND ({picked})"

# Document search: ts_headline + detoasting the matched transcript bodies
# (content averages 43KB and is TOASTed) costs ~40ms/row, so the cost scales with
# how many rows we snippet. The unified search over-fetches (limit + 100) to mix
# across types, but every document shares a constant score=1.0 (the buffer never
# changes their order), so snippeting 120 rows to show ~20 is pure waste. Cap the
# rows we rank+snippet to a page's worth: turns a ~5s document search into <1s.
DOCUMENT_RESULT_CAP = 25

# A common 2-word query (e.g. "school board") matches ~half of the 119k
# transcripts; ts_rank-sorting that whole set detoasts every large content_tsv
# and stalls ~12s. Instead we pull a bounded, GIN-indexed pool of the most
# RECENT matches and rank only that pool — turning the 12s into <200ms. The pool
# is sized to cover the requested page; results are still ordered by ts_rank
# (relevance) within it, with recency as the tie-break.
DOCUMENT_CANDIDATE_POOL = 400

# Meeting search snippets its unanalyzed (transcript) leg with the SAME
# ts_headline over 43KB-avg TOASTed content as document search, so it has the
# identical cost profile: ~40ms/row, scaling with the number of rows snippeted.
# The unified search over-fetches (limit + 100) to mix across types, but every
# meeting carries a constant score (1.0 analyzed / 0.5 pending — the buffer never
# reorders them), so headlining ~101 transcripts to surface ~20 is pure waste and
# was the dominant cost of a broad meetings search (~4.5s -> the homepage's
# fetch-abort window). Cap the rows we snippet to a page's worth, exactly like
# DOCUMENT_RESULT_CAP. The accurate count (count_events) still drives the tab
# badge/pager total, so capping returned rows doesn't distort the count.
MEETING_RESULT_CAP = 25

# Meeting search's unanalyzed (transcript) leg matches the same ~119k-row
# event_documents corpus document search does, so a broad term ("water") matches
# ~72k rows. DISTINCT ON (video_id) over that whole match set sorts ~72k rows
# (multi-second) just to surface the most-recent ~25. Mirror DOCUMENT_CANDIDATE_POOL:
# pull a bounded pool of the most RECENT matches (cheap — GIN match + a top-N sort
# by event_date) and dedup only that pool. The merged feed sorts by date DESC and
# shows a page, so the most-recent pool yields exactly the displayed rows.
MEETING_CANDIDATE_POOL = 400

# Meeting documents (agendas, minutes) get the same treatment: rank the newest matches, highlight one page (#4140).
MEETING_DOC_CANDIDATE_POOL = 200
MEETING_DOC_SNIPPET_CHARS = 50_000

# Connection pools (created on first request)
_db_pool = None  # Production database pool (Neon)
_db_pool_lock: asyncio.Lock | None = None

# Does event_documents have the stored content_tsv here? None until has_stored_transcript_tsv has looked.
_stored_transcript_tsv: Optional[bool] = None
# Is it filled for every transcript? None until phrase_on_stored_tsv has looked.
_stored_transcript_tsv_filled: Optional[bool] = None


def _raw_speaker_slugs(value: Any) -> List[str]:
    """A decision's `speaker_ids` (a jsonb array of person_id slugs from public.decision_speakers; the pool has no jsonb
    codec so it arrives as text) as a list. They hold residents' full names: never serve them as they are."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return []
    return [s for s in value if isinstance(s, str)] if isinstance(value, list) else []


def _parse_speaker_slugs(value: Any, *, school_board: bool = False) -> List[str]:
    """
    A decision's `speaker_ids` as privacy-redacted speaker slugs (#4744), [] when null/missing/not-a-list. At a school
    board, only the officials' (#5610).
    """
    from api.routes.decision_people import redact_speaker_slugs

    return redact_speaker_slugs(_raw_speaker_slugs(value), school_board=school_board)

# State name to code mapping for input normalization
STATE_NAME_TO_CODE = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY',
    'District of Columbia': 'DC', 'Puerto Rico': 'PR', 'Guam': 'GU', 'Virgin Islands': 'VI'
}

# SQL CASE mapping a 2-letter code back to a full state name, derived from
# STATE_NAME_TO_CODE so the two never drift. Used to recover the full `state`
# name when serving orgs from mdm_organization (which carries only state_code).
# References an unqualified `state_code` so it can run in an outer projection over
# already-filtered/capped rows (computing this 50-branch CASE per row before the
# candidate cap, over the full 3.6M-row join, was a major org-search slowdown).
_STATE_NAME_CASE = "CASE state_code\n" + "\n".join(
    f"                    WHEN '{code}' THEN '{name.replace(chr(39), chr(39) * 2)}'"
    for name, code in STATE_NAME_TO_CODE.items()
) + "\n                    ELSE NULL END"

# Python reverse of STATE_NAME_TO_CODE: 2-letter code -> full state name. Used
# to render human-friendly locations ("MA" -> "Massachusetts") in serving
# strings (e.g. the grant subtitle) without a round-trip to the DB CASE above.
_STATE_CODE_TO_NAME = {code: name for name, code in STATE_NAME_TO_CODE.items()}


def normalize_state_input(state: Optional[str]) -> Optional[str]:
    """
    Normalize state input to 2-letter code.
    
    Accepts:
    - 2-letter codes: 'MA', 'ma' -> 'MA'
    - Full names: 'Massachusetts', 'massachusetts' -> 'MA'
    - Already uppercase codes: 'MA' -> 'MA'
    
    Returns:
        2-letter uppercase state code or None
    """
    if not state:
        return None
    
    state_stripped = state.strip()
    
    # If already a 2-letter code, return uppercase
    if len(state_stripped) == 2:
        return state_stripped.upper()
    
    # Check if it's a full state name (case-insensitive)
    for name, code in STATE_NAME_TO_CODE.items():
        if name.lower() == state_stripped.lower():
            return code
    
    # If not found, return uppercase version of input (might be invalid but let DB handle it)
    return state_stripped.upper()


# --- Natural-language place detection ---------------------------------------
# Lower-cased "full state name -> code" and the set of valid 2-letter codes,
# derived from STATE_NAME_TO_CODE so they never drift. Used to recognise a
# trailing US state in a free-text search query ("atlanta georgia", "tuscaloosa al").
_STATE_NAME_LOWER = {name.lower(): code for name, code in STATE_NAME_TO_CODE.items()}
_STATE_CODES = set(STATE_NAME_TO_CODE.values())
# Longest state name in tokens ("District of Columbia" = 3) so we know how far
# back to look when matching a multiword trailing state.
_MAX_STATE_TOKENS = max(len(name.split()) for name in STATE_NAME_TO_CODE)


def _match_trailing_state(tokens: List[str]) -> tuple:
    """Return (state_code, tokens_consumed) when `tokens` END with a US state.

    Matches a multiword full name first ("new york", "north carolina"), then a
    single-word name, then a trailing 2-letter code (only when other tokens
    precede it, so a bare "ga" isn't treated as a state). Returns (None, 0) otherwise.
    """
    for n in range(min(_MAX_STATE_TOKENS, len(tokens)), 0, -1):
        phrase = " ".join(tokens[-n:]).lower()
        if phrase in _STATE_NAME_LOWER:
            return _STATE_NAME_LOWER[phrase], n
    if len(tokens) >= 2 and tokens[-1].upper() in _STATE_CODES:
        return tokens[-1].upper(), 1
    return None, 0



# The meeting-document search vector, computed from the text (#557): the served copy
# no longer carries a stored content_tsv (24 MB). Same inputs as the old stored vector.
_MEETING_DOC_TSV = (
    "to_tsvector('english', coalesce(content, '') || ' ' || coalesce(meeting_title, '') "
    "|| ' ' || coalesce(body_name, ''))"
)
# Ranking reads only the opening of each candidate's text; matching and the total use all of it (#4140).
_MEETING_DOC_RANK_TSV = _MEETING_DOC_TSV.replace("coalesce(content, '')", "left(coalesce(content, ''), 20000)")

async def detect_place_in_query(query: Optional[str]) -> tuple:
    """Detect a "<city> <state>" place inside a free-text search query.

    A query like "atlanta georgia" is a PLACE, not a full-text term: without
    this it matches rows whose *name* contains those words (e.g. orgs literally
    named "...Atlanta Georgia..." that are actually in Alpharetta/Columbus)
    instead of scoping to the city. When the trailing tokens name a US state AND
    the leading tokens name a REAL city/town in that state (DB-verified), promote
    them to explicit (state_code, city) filters and return the residual query.

    Returns (residual_query, state_code, city_name):
      - "atlanta georgia"     -> (None, "GA", "Atlanta")
      - "tuscaloosa al"       -> (None, "AL", "Tuscaloosa")
      - "fluoride atlanta ga" -> ("fluoride", "GA", "Atlanta")
      - "budget georgia"      -> ("budget georgia", None, None)  # 'budget' isn't a GA city
      - "indiana jones"       -> ("indiana jones", None, None)   # no TRAILING state

    Conservative by design: only promotes when a city is DB-verified, so a
    surname ending in a state-like word ("Jordan Washington") is left as text.
    """
    if not query or not query.strip():
        return query, None, None
    tokens = [t for t in re.split(r"[\s,]+", query.strip()) if t]
    if len(tokens) < 2:
        return query, None, None

    state_code, consumed = _match_trailing_state(tokens)
    if not state_code:
        return query, None, None

    leading = tokens[:-consumed]
    if not leading:
        # Bare state ("georgia") — leave untouched; the explicit state filter is
        # the right tool for a whole-state browse, and a lone word is too easily
        # a name/term to silently scope.
        return query, None, None

    # Try the longest trailing slice of the leading tokens as a city first
    # (covers multiword cities like "san francisco"), shrinking from the left
    # until one verifies against the jurisdictions table.
    pool = await get_db_pool()
    for start in range(len(leading)):
        candidate = " ".join(leading[start:])
        row = await pool.fetchrow(
            """
            SELECT name FROM jurisdictions
            WHERE lower(name) = lower($1) AND state_code = $2
              AND jurisdiction_type IN ('city', 'town')
            LIMIT 1
            """,
            candidate,
            state_code,
        )
        if row:
            residual = " ".join(leading[:start]).strip() or None
            return residual, state_code, row["name"]

    # Trailing state present but no recognizable city: leave the query untouched
    # rather than risk a false-positive state filter on a surname/plain term.
    return query, None, None


@dataclass
class SearchResult:
    """Search result data class"""
    result_type: str
    title: str
    subtitle: str
    description: str
    # None when the row has no stable detail key (e.g. an MDM person with a
    # null person_uid) — the frontend renders these as non-clickable so they
    # can't navigate to a 404.
    url: Optional[str]
    score: float
    metadata: dict


async def get_db_pool():
    """Get or create database connection pool (locked so concurrent callers share one pool)."""
    global _db_pool, _db_pool_lock
    if _db_pool is not None:
        return _db_pool
    if _db_pool_lock is None:
        _db_pool_lock = asyncio.Lock()
    async with _db_pool_lock:
        if _db_pool is None:
            if not DATABASE_URL:
                raise ValueError("DATABASE_URL not configured")

            db_type = "Development (Local PostgreSQL)" if NEON_DATABASE_URL_DEV else "Production (Neon)"
            logger.info(f"🗄️  Creating connection pool to {db_type}")

            from api import db_activity

            _db_pool = await create_serving_pool(
                DATABASE_URL, min_size=2, max_size=20,
                # Each query's outcome is noted so /api/ready needn't wake the database to probe it (#3539).
                init=db_activity.init_connection,
            )
    return _db_pool


_admin_db_pool = None  # Admin-login pool (#4171); the main pool when NEON_DATABASE_URL_ADMIN is unset
_admin_db_pool_lock = None


async def get_admin_db_pool():
    """Pool on the admin login (``NEON_DATABASE_URL_ADMIN``, else the main URL).

    Only for routes that also depend on ``require_admin``; a test enforces it.
    """
    global _admin_db_pool, _admin_db_pool_lock
    admin_url = os.getenv("NEON_DATABASE_URL_ADMIN")
    if not admin_url or admin_url == DATABASE_URL:
        return await get_db_pool()
    if _admin_db_pool is not None:
        return _admin_db_pool
    if _admin_db_pool_lock is None:
        _admin_db_pool_lock = asyncio.Lock()
    async with _admin_db_pool_lock:
        if _admin_db_pool is None:
            logger.info("🗄️  Creating admin connection pool")
            _admin_db_pool = await create_serving_pool(admin_url, min_size=1, max_size=5)
    return _admin_db_pool


# In-process cache for the county -> (city names, county name) crosswalk lookup.
# Keyed by the 5-digit county_fips. The crosswalk is tiny + static, so a plain
# module-level dict (no TTL) is sufficient; a process restart re-warms it.
_COUNTY_CROSSWALK_CACHE: dict[str, tuple[list[str], Optional[str]]] = {}


async def resolve_county_crosswalk(
    county_fips: Optional[str],
) -> tuple[list[str], Optional[str]]:
    """Resolve a 5-digit county FIPS to the city/town names in it + the county name.

    Reads public.jurisdiction_county_crosswalk (a raw-DDL view, NOT a dbt model)
    which maps a county_fips to every city/town NAME in that county plus the
    county's own name. The connection pool sets search_path to include `public`,
    so the unqualified `jurisdiction_county_crosswalk` resolves there — exactly
    like every other unqualified public relation referenced in this module
    (event_meeting, event_decision, event_documents, contact_official, ...).

    Returns a tuple of (city_names, county_name). On empty/unresolvable input,
    or any error, returns ([], None) — callers MUST treat an empty name list as
    "match nothing" (append FALSE) so an unresolvable county never silently
    widens a geo leg to the whole state.

    Results are memoized per county_fips in a module-level dict (in-process).
    """
    if not county_fips or not county_fips.strip():
        return ([], None)
    key = county_fips.strip()
    cached = _COUNTY_CROSSWALK_CACHE.get(key)
    if cached is not None:
        return cached

    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT name, county_name FROM jurisdiction_county_crosswalk "
                "WHERE county_fips = $1",
                key,
            )
        names = [r["name"] for r in rows if r["name"]]
        county_name = next(
            (r["county_name"] for r in rows if r["county_name"]), None
        )
        result = (names, county_name)
        _COUNTY_CROSSWALK_CACHE[key] = result
        return result
    except Exception as e:
        logger.error(f"County crosswalk resolve error for {key!r}: {e}")
        return ([], None)


async def resolve_county_city_names(county_fips: Optional[str]) -> list[str]:
    """The government names a county scope holds: its city/town names and the county's own (see resolve_county_crosswalk).

    The county's own name is what keeps its commission's meetings and decisions in "all of <County>" (#5385). Empty for
    an unresolvable county.
    """
    names, county_name = await resolve_county_crosswalk(county_fips)
    if names and county_name and county_name not in names:
        return [*names, county_name]
    return names


async def resolve_county_name(county_fips: Optional[str]) -> Optional[str]:
    """Return just the county display name for a county_fips (see resolve_county_crosswalk)."""
    _, county_name = await resolve_county_crosswalk(county_fips)
    return county_name


# A place name as a reader types it (#5568): "Winston-Salem" is "winston salem", "O’Fallon" (a phone's curly mark) is
# "ofallon", "Cañon" is "canon", and "Saint", "Mt" and "Ft" are the forms the Census uses. The last characters of the first
# list have no partner in the second, so they are dropped.
_ACCENTS = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n"}
_NAME_FROM = "".join(_ACCENTS) + "-.,\'’‘`"
_NAME_TO = "".join(_ACCENTS.values()) + " "
_SHORT_FORMS = {"saint": "st", "mt": "mount", "ft": "fort"}


def _plain_name_sql(expr: str) -> str:
    """The name in plain letters, with a space in front so that a short form is only ever a whole word."""
    quoted = _NAME_FROM.replace("'", "''")
    plain = f"' ' || translate(lower({expr}), '{quoted}', '{_NAME_TO}')"
    for typed, listed in _SHORT_FORMS.items():
        plain = f"replace({plain}, ' {typed} ', ' {listed} ')"
    return f"({plain})"


# The everyday part of a name: a city merged with its county is shown as "Nashville (Metro Nashville and Davidson County)",
# "Lexington-Fayette urban county" or "Hartsville/Trousdale County". A county keeps its hyphen: "Miami" isn't Miami-Dade.
_EVERYDAY_NAME = (
    "CASE WHEN jurisdiction_type IN ('city', 'town') "
    "THEN split_part(split_part(split_part(display_name, ' (', 1), '/', 1), '-', 1) "
    "ELSE split_part(display_name, ' (', 1) END"
)

# A row that stands in for a government listed under the same name (#5568): the Census draws a "Lexington" inside the town
# of Lexington, MA, and keeps a second "Louisville" beside the merged one. The meetings are the government's (#2895).
_NAMESAKE = (
    "(jurisdiction_type = 'city' AND NOT is_government AND (COALESCE(governing_basis, '') = 'consolidated_city' OR ("
    "COALESCE(governing_basis, '') = 'town_or_township' AND regexp_replace(governing_jurisdiction_id, '_[0-9]+$', '') = "
    "regexp_replace(jurisdiction_id, '_[0-9]+$', ''))))"
)
# Neither a government nor a community of its own: a Census area ("Tuscaloosa CCD") or a namesake.
_NOT_ITS_OWN_PLACE = f"((jurisdiction_type = 'town' AND NOT is_government) OR {_NAMESAKE})"

# How large a place counts when names tie. A township that shares its name with a city in the same state surrounds it, so
# it is often the larger of the two; the words "Nashville, IL" mean the city, and the township comes right after it. In
# these states a "town" is a town (the site names them so too), and size alone decides: Hempstead, NY.
_TOWN_STATES_SQL = "('CT', 'MA', 'ME', 'NH', 'NY', 'RI', 'VT', 'WI')"
_SIZE_AMONG_NAMESAKES = (
    f"CASE WHEN type = 'town' AND state_code NOT IN {_TOWN_STATES_SQL} "
    "THEN LEAST(population, MIN(population) FILTER (WHERE type = 'city' AND area_rank = 0) "
    "OVER (PARTITION BY name, state_code) - 1) ELSE population END"
)

# A whole name beats a name that starts with the words, which beats a name that only holds them (a text rank is
# always below 1). Without this "Springfield" led with school districts, not with the cities called Springfield.
WHOLE_NAME_SCORE = 3
RUN_TOGETHER_SCORE = 2.5  # the whole name, but for its spaces: "mountainbrook" is Mountain Brook (#5766)
NAME_START_SCORE = 2

# Letters a name needs before it is also compared without its spaces. Shorter ones ("newt") would match by chance.
_RUN_TOGETHER_MIN = 6

# Words too common to look a name up by: the text index drops them.
_NAME_STOP_WORDS = frozenset({"a", "an", "and", "at", "by", "for", "in", "of", "on", "the", "to"})


def _name_tests_sql(
    name_expr: str, q_param: str, everyday: Optional[str] = None, in_state: Optional[Tuple[str, str]] = None,
) -> Tuple[str, str]:
    """Two tests of a named row: the words are its whole name, and its name starts with the words.

    ``everyday`` is the part of the name people use, which counts as the whole of it. ``in_state`` is the other reading of
    "Nashville TN": the parameters holding the name and the state.
    """
    name = _plain_name_sql(name_expr)

    def whole(words: str) -> str:
        return f"({name} = {words}" + (f" OR {_plain_name_sql(everyday)} = {words})" if everyday else ")")

    words = _plain_name_sql(f"btrim({q_param}::text)")
    is_whole, is_start = whole(words), f"starts_with({name}, {words} || ' ')"
    if in_state:
        short, there = _plain_name_sql(f"{in_state[0]}::text"), f"state_code = {in_state[1]}"
        is_whole = f"({is_whole} OR ({there} AND {whole(short)}))"
        is_start = f"({is_start} OR ({there} AND starts_with({name}, {short} || ' ')))"
    return is_whole, is_start


def _name_score_sql(tests: Tuple[str, str], rank: str, run_together: Optional[str] = None) -> str:
    """The score of a named row: the whole name, the whole name but for its spaces, a name starting with the words, then
    the text rank."""
    spaced = f"WHEN {run_together} THEN {RUN_TOGETHER_SCORE} " if run_together else ""
    return f"CASE WHEN {tests[0]} THEN {WHOLE_NAME_SCORE} {spaced}WHEN {tests[1]} THEN {NAME_START_SCORE} ELSE {rank} END"


def run_together(name: Optional[str]) -> Optional[str]:
    """A typed name without its spaces, or None when it is too short to compare that way (#5766)."""
    joined = "".join(re.findall(r"[^\W_]+", (name or "").lower()))
    return joined if len(joined) >= _RUN_TOGETHER_MIN else None


def _run_together_sql(q_param: str, in_state: Optional[Tuple[str, str]] = None, starts: bool = False) -> str:
    """A place whose name is the words but for the spaces: "mountainbrook", "south field". ``starts``: so far."""
    def test(words: str) -> str:
        typed = f"replace({_plain_name_sql(f'btrim({words}::text)')}, ' ', '')"
        names = ("display_name",) if starts else ("display_name", _EVERYDAY_NAME)
        listed = [f"replace({_plain_name_sql(n)}, ' ', '')" for n in names]
        return "(" + " OR ".join(f"starts_with({n}, {typed})" if starts else f"{n} = {typed}" for n in listed) + ")"

    return f"({test(q_param)} OR (state_code = {in_state[1]} AND {test(in_state[0])}))" if in_state else test(q_param)


def run_together_prefixes(joined: str) -> str:
    """What the text index is asked for a name compared without its spaces: a word starting like it ("moun" for
    "mountainbrook", or Southfield for "south field"), or a short first word of its own ("el" for "elpaso")."""
    return " | ".join([name_start_prefixes(joined), joined[:2], joined[:3]])


def split_typed_place(typed: str) -> Tuple[str, str]:
    """("Auburn", "al") from "Auburn, AL": the name typed so far, and the start of a state after a comma."""
    name, _, region = (typed or "").partition(",")
    return name.strip(), region.strip().lower()


def name_and_state(typed: Optional[str]) -> Optional[Tuple[str, str]]:
    """("Nashville", "TN") from "Nashville TN" or "nashville, tennessee"; None when the words don't end in a state."""
    tokens = [t for t in re.split(r"[\s,]+", (typed or "").strip()) if t]
    code, used = _match_trailing_state(tokens)
    name = " ".join(tokens[:-used]) if code else ""
    return (name, code) if name else None


def name_start_word(name: str) -> Optional[str]:
    """The longest word of a name being typed, for the text index; None when there is nothing to look up."""
    words = [_SHORT_FORMS.get(w, w) for w in re.findall(r"[^\W_]+", (name or "").lower()) if w not in _NAME_STOP_WORDS]
    return max(reversed(words), key=len) if words else None


def name_start_prefixes(word: str) -> str:
    """The first letters of a word for the text index, which keeps accents: "cano" also looks for "caño"."""
    typed = word[:4]
    plain = "".join(_ACCENTS.get(c, c) for c in typed)
    accented = [plain[:i] + a + plain[i + 1:] for i, c in enumerate(plain) for a, p in _ACCENTS.items() if p == c]
    return " | ".join(f"{p}:*" for p in dict.fromkeys([typed, plain, *accented]))


def _jurisdiction_branches(
    query: Optional[str],
    state: Optional[str],
    city: Optional[str],
    jurisdiction_levels: Optional[List[str]],
    geoid: Optional[str],
    district_functions: Optional[List[str]],
    district_county_id: Optional[str],
    min_population: Optional[int],
    has_website: bool,
    with_nicknames: bool = False,
    name_starts: bool = False,
    place_ids: Optional[List[str]] = None,
) -> Tuple[List[str], List[Any]]:
    """The SELECTs (places, special districts) a jurisdictions search reads, and their parameters.

    The result list and its count (#4145) are both built from this, so they can't disagree. No SELECT means no match.
    ``with_nicknames`` (#4425): words also match a place's Wikidata nicknames (``place_nickname.nicknames``); the row's
    ``matched_nickname`` names the one that matched, and its score is the better of the name's and the nickname's.
    Only when ``place_nickname`` is served (see ``place_nicknames_served``).
    ``name_starts`` (#5568): the words are a name still being typed, so a place matches when its name starts with them
    ("tusca" finds Tuscaloosa; "auburn, a" finds the Auburns in states starting with a; "auburn al" the one in Alabama).
    A row that is no place of its own (``_NOT_ITS_OWN_PLACE``) is left out.
    ``place_ids`` (#5568): the places of a typed ZIP code, largest share of its people first. They replace the words.
    """
    # Map frontend level IDs to database types
    level_mapping = {
        'city': 'city',
        'county': 'county',
        'town': 'town',
        'village': 'village',
        'school_district': 'school_district',
        'special_district': 'special_district',
        'state': 'state'
    }

    # #2873: which tables to read. Special districts live in public.special_districts (until #2880).
    functions = [f.strip() for f in (district_functions or []) if f and f.strip()]
    district_county = (district_county_id or '').strip()
    levels = set(jurisdiction_levels or [])
    include_districts = bool(functions) or bool(district_county) or 'special_district' in levels
    include_places = (
        not functions and not district_county and (not levels or bool(levels - {'special_district'}))
    )
    if geoid and geoid.strip():
        include_districts = False  # a GEOID names a Census place; districts have none
    if min_population:
        include_districts = False  # districts have no population on record (#4145)
    if name_starts or place_ids is not None:
        include_districts = False  # both name places
    if not include_places and not include_districts:
        return [], []

    # Build SQL query
    where_clauses = []
    params = []
    param_idx = 1
    has_query = query and query.strip() and place_ids is None
    region = ""
    short = name_and_state(query) if has_query else None  # "Nashville TN" may be the Nashville in Tennessee
    if has_query and name_starts:
        if ',' in query:
            short = None  # what follows the comma is read as the start of a state, below
        query, region = split_typed_place(query)
        # "Port Washington" and the Ports in Washington both hold "port", so that is the word to look up.
        start_word = name_start_word(short[0] if short else query)
        if not start_word:
            return [], []

    # Text search filter first (if present) - must be $1 for score calculation
    score_param_idx = None
    in_state = None  # the parameters of the other reading of "Nashville TN"
    joined = None  # the typed name without its spaces, when it is long enough to compare that way
    if place_ids is not None:
        where_clauses.append(f"jurisdiction_id = ANY(${param_idx}::text[])")
        params.append(list(place_ids))
        param_idx += 1
    elif has_query and name_starts:
        # The text index finds names holding a word that starts like the longest one typed (its first letters as
        # typed, or its stem); the name itself then has to start with everything typed.
        plain, words = _plain_name_sql("display_name"), _plain_name_sql(f"${param_idx}::text")
        joined = run_together(short[0] if short else query)
        prefixes = name_start_prefixes(start_word) + (f" | {run_together_prefixes(joined)}" if joined else "")
        where_clauses.append(
            f"to_tsvector('english', COALESCE(search_text, display_name)) @@ "
            f"(to_tsquery('simple', ${param_idx + 1}) || to_tsquery('english', ${param_idx + 2}))"
        )
        params.extend([query, prefixes, f"{start_word}:*"])
        score_param_idx = param_idx
        param_idx += 3
        starts = f"starts_with({plain}, {words})"
        if short:
            in_state = (f"${param_idx}", f"${param_idx + 1}")
            params.extend(short)
            param_idx += 2
            starts = (
                f"({starts} OR (state_code = {in_state[1]} AND "
                f"starts_with({plain}, {_plain_name_sql(f'{in_state[0]}::text')})))"
            )
        if joined:
            starts = f"({starts} OR {_run_together_sql(f'${score_param_idx}', in_state, starts=True)})"
        where_clauses.append(starts)
        if region:
            where_clauses.append(
                f"(starts_with(lower(state_code), ${param_idx}) OR starts_with(lower(state_name), ${param_idx}))"
            )
            params.append(region)
            param_idx += 1
    elif has_query:
        # Use search_text field which includes name + state + type for better matching
        name_match = f"to_tsvector('english', COALESCE(search_text, display_name)) @@ plainto_tsquery('english', ${param_idx})"
        if with_nicknames:
            name_match = (
                # The ids are worked out once (an uncorrelated ARRAY), so the name's text index still serves the
                # name side and the primary key the nickname side.
                f"({name_match} OR jurisdiction_id = ANY(ARRAY(SELECT pn.jurisdiction_id FROM place_nickname pn, "
                f"unnest(pn.nicknames) nick WHERE to_tsvector('english', nick) @@ plainto_tsquery('english', ${param_idx}))))"
            )
        params.append(query)
        score_param_idx = param_idx
        param_idx += 1
        if include_places and short:
            in_state = (f"${param_idx}", f"${param_idx + 1}")
            params.extend(short)
            param_idx += 2
        start_word = name_start_word(short[0] if short else query)
        if include_places and start_word:
            # A whole name typed another way than it is listed: "Saint Louis", "Ft Worth", "Canon City" (#5568).
            is_whole = _name_tests_sql('display_name', f"${score_param_idx}", _EVERYDAY_NAME, in_state)[0]
            joined = run_together(short[0] if short else query)
            prefixes = name_start_prefixes(start_word)
            if joined:  # "mountainbrook" (#5766)
                is_whole = f"({is_whole} OR {_run_together_sql(f'${score_param_idx}', in_state)})"
                prefixes += f" | {run_together_prefixes(joined)}"
            name_match = (
                f"({name_match} OR (to_tsvector('english', COALESCE(search_text, display_name)) @@ "
                f"to_tsquery('simple', ${param_idx}) AND {is_whole}))"
            )
            params.append(prefixes)
            param_idx += 1
        where_clauses.append(name_match)

    # State filter
    state_param_idx = city_param_idx = None
    if state:
        where_clauses.append(f"state_code = ${param_idx}")
        params.append(state.upper())
        state_param_idx = param_idx
        param_idx += 1

    # City filter
    if city:
        where_clauses.append(f"LOWER(display_name) LIKE LOWER(${param_idx})")
        params.append(f"%{city}%")
        city_param_idx = param_idx
        param_idx += 1

    # Exact GEOID filter (homepage Browse places deep links).
    if geoid and geoid.strip() and include_places:
        where_clauses.append(f"geoid = ${param_idx}")
        params.append(geoid.strip())
        param_idx += 1

    # Jurisdiction level filter
    if jurisdiction_levels and include_places:
        db_types = [level_mapping.get(level) for level in jurisdiction_levels
                    if level_mapping.get(level) and level != 'special_district']
        if db_types:
            placeholders = ','.join([f"${param_idx + i}" for i in range(len(db_types))])
            # Filter on the canonical jurisdiction_type column (the mart exposes
            # the API-level values city/county/town/.../state under that name).
            where_clauses.append(f"jurisdiction_type IN ({placeholders})")
            params.extend(db_types)
            param_idx += len(db_types)

    # Minimum population and website (#4145). A place with no population on record is left out, never guessed in.
    if min_population:
        where_clauses.append(f"population >= ${param_idx}")
        params.append(int(min_population))
        param_idx += 1
    if has_website:
        where_clauses.append("NULLIF(btrim(website_url), '') IS NOT NULL")
    if name_starts:
        where_clauses.append(f"NOT {_NOT_ITS_OWN_PLACE}")

    # Build final WHERE clause
    where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

    # #2873: special districts come from their own table, with the same text, state and city filters.

    d_where = []
    if has_query:
        d_where.append(
            f"to_tsvector('english', name || ' ' || COALESCE(district_function, '') || ' ' || "
            f"COALESCE(county_name, '')) @@ plainto_tsquery('english', ${score_param_idx})"
        )
    if state:
        d_where.append(f"state_code = ${state_param_idx}")
    if city:
        d_where.append(f"LOWER(mailing_city) LIKE LOWER(${city_param_idx})")
    if functions:
        d_where.append(f"district_function_code = ANY(${param_idx}::text[])")
        params.append(functions)
        param_idx += 1
    if district_county:
        d_where.append(f"county_jurisdiction_id = ${param_idx}")
        params.append(district_county)
        param_idx += 1
    if has_website:
        d_where.append("NULLIF(btrim(website_url), '') IS NOT NULL")
    d_where_sql = " AND ".join(d_where) if d_where else "TRUE"

    nickname_col = "NULL::text as matched_nickname"
    if place_ids is not None:
        # The ZIP's largest place first.
        select_score = "1.0 / array_position($1::text[], jurisdiction_id::text) as score"
    elif has_query:
        q_param = f"${score_param_idx}"
        text_rank = f"ts_rank(to_tsvector('english', COALESCE(search_text, display_name)), plainto_tsquery('english', {q_param}))"
        if with_nicknames and not name_starts:
            nick_hit = (
                f"FROM place_nickname pn, unnest(pn.nicknames) nick WHERE pn.jurisdiction_id = jurisdictions.jurisdiction_id "
                f"AND to_tsvector('english', nick) @@ plainto_tsquery('english', ${score_param_idx})"
            )
            text_rank = (
                f"GREATEST({text_rank}, COALESCE((SELECT max(ts_rank(to_tsvector('english', nick), "
                f"plainto_tsquery('english', {q_param}))) {nick_hit}), 0))"
            )
            nickname_col = f"(SELECT min(nick) {nick_hit}) as matched_nickname"
        if name_starts:
            # Of two names that start the same, the town comes before the county ("tusca": Tuscaloosa, then its county).
            text_rank = "1"
        name_score = _name_score_sql(
            _name_tests_sql('display_name', q_param, _EVERYDAY_NAME, in_state), text_rank,
            _run_together_sql(q_param, in_state) if joined else None,
        )
        select_score = (
            f"({name_score}) - CASE WHEN jurisdiction_type = 'county' THEN 0.5 ELSE 0 END as score"
            if name_starts else f"{name_score} as score"
        )
        d_rank = (
            f"ts_rank(to_tsvector('english', name || ' ' || COALESCE(district_function, '') || ' ' || "
            f"COALESCE(county_name, '')), plainto_tsquery('english', {q_param}))"
        )
        d_score = f"{_name_score_sql(_name_tests_sql('name', q_param), d_rank)} as score"
    else:
        select_score = "1.0 as score"
        d_score = "1.0 as score"

    branches = []
    if include_places:
        branches.append(f"""
            SELECT display_name as name, jurisdiction_type as type, state_code, state_name as state,
                   county_name as county, geoid, population, latitude, longitude, website_url,
                   jurisdiction_id, NULL::text as district_function_code, NULL::text as district_function,
                   NULL::boolean as is_tracked, 0 as tracked_rank, {select_score}, {nickname_col},
                   CASE WHEN {_NOT_ITS_OWN_PLACE} THEN 1 ELSE 0 END as area_rank, is_government, lsad
            FROM jurisdictions
            WHERE {where_sql}""")
    if include_districts:
        # Tracked districts (#2874) first among equal scores.
        branches.append(f"""
            SELECT name, 'special_district' as type, state_code, state_name as state,
                   county_name as county, NULL::text as geoid, NULL::bigint as population,
                   NULL::double precision as latitude, NULL::double precision as longitude, website_url,
                   jurisdiction_id, district_function_code, district_function,
                   is_tracked, CASE WHEN is_tracked THEN 0 ELSE 1 END as tracked_rank, {d_score},
                   NULL::text as matched_nickname, 0 as area_rank, NULL::boolean as is_government, NULL::text as lsad
            FROM special_districts
            WHERE {d_where_sql}""")
    if not branches:
        return [], []
    return branches, params


# ``at`` is None until the first live check (#4471). Do not use 0.0: on a young
# process ``time.monotonic() < 300`` would skip the query forever.
_NICKNAMES_SERVED: Dict[str, Any] = {"ok": False, "at": None}


async def place_nicknames_served(pool: Any) -> bool:
    """Whether ``place_nickname`` is in the serving schema (#4425), checked at most every 5 minutes.

    A database that hasn't published it yet must still answer place searches, by name only.
    A never-checked cache (``at is None``) always runs ``to_regclass`` (#4471).
    Callers that arrive while a check is running wait for its answer (#5086): the place listing and its count run
    at the same time, and the count used to see the check's start time and answer "not served" for five minutes.
    """
    import asyncio
    import time

    now = time.monotonic()
    if _NICKNAMES_SERVED["ok"]:
        return True
    pending = _NICKNAMES_SERVED.get("pending")
    if pending is not None:
        return bool(await asyncio.shield(pending))
    at = _NICKNAMES_SERVED["at"]
    if at is not None and now - at < 300:
        return False
    _NICKNAMES_SERVED["at"] = now
    answer = asyncio.get_running_loop().create_future()
    _NICKNAMES_SERVED["pending"] = answer
    ok = False
    try:
        async with pool.acquire() as conn:
            ok = bool(await conn.fetchval("SELECT to_regclass('place_nickname') IS NOT NULL"))
    except Exception as e:  # noqa: BLE001 - an unanswered check means search by name only
        logger.warning(f"place_nickname check failed, searching places by name only: {e}")
    finally:
        _NICKNAMES_SERVED["ok"] = ok
        _NICKNAMES_SERVED.pop("pending", None)
        if not answer.done():
            answer.set_result(ok)
    return ok


async def _jurisdiction_branches_served(
    pool: Any, query: Optional[str], *args: Any, **match: Any
) -> Tuple[List[str], List[Any]]:
    """``_jurisdiction_branches`` with nicknames when they can matter (#4425): words, a places branch, and a served
    ``place_nickname``. A districts-only search, or one with no words, never asks whether the table is there."""
    branches, params = _jurisdiction_branches(query, *args, **match)
    if match.get("name_starts") or match.get("place_ids") is not None:
        return branches, params  # a name being typed, or a ZIP's places: nicknames don't apply
    has_places = any("FROM jurisdictions" in b for b in branches)
    if query and query.strip() and has_places and await place_nicknames_served(pool):
        return _jurisdiction_branches(query, *args, with_nicknames=True, **match)
    return branches, params


async def _place_counties(conn: Any, geoids: List[str]) -> Dict[str, str]:
    """The county each place is in, by geoid, so two places of the same name can be told apart (#5568).

    The first five digits of a township's ten-digit geoid are its county's. A city's seven digits don't hold one, so its
    county comes from the crosswalk, which names one county for a city that reaches into several. A city with more people
    than that county is not in it (New York is not in Kings County), so it is left out, like a place with neither.
    """
    parts = {g: g[:5] for g in geoids if len(g) == 10}
    cities = [g for g in geoids if len(g) == 7]
    found: Dict[str, str] = {}
    try:
        if parts:
            counties = {r['geoid']: r['display_name'] for r in await conn.fetch(
                "SELECT geoid, display_name FROM jurisdictions WHERE jurisdiction_type = 'county' AND geoid = ANY($1::text[])",
                sorted(set(parts.values())),
            )}
            found.update({g: counties[c] for g, c in parts.items() if counties.get(c)})
        if cities:
            found.update({r['geoid']: r['county_name'] for r in await conn.fetch(
                "SELECT x.geoid, x.county_name FROM jurisdiction_county_crosswalk x WHERE x.geoid = ANY($1::text[]) "
                "AND NOT EXISTS (SELECT 1 FROM jurisdictions p JOIN jurisdictions c ON c.geoid = x.county_fips "
                "WHERE p.geoid = x.geoid AND p.population > c.population)", cities,
            ) if r['county_name']})
    except Exception as e:  # the places are still right without their counties
        logger.warning(f"County names for places not read: {e}")
    return found


async def search_jurisdictions_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_levels: Optional[List[str]] = None,
    geoid: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    district_functions: Optional[List[str]] = None,
    district_county_id: Optional[str] = None,
    min_population: Optional[int] = None,
    has_website: bool = False,
    name_starts: bool = False,
    zip_code: Optional[str] = None,
    place_ids: Optional[List[str]] = None,
) -> List[SearchResult]:
    """
    Search jurisdictions using PostgreSQL full-text search

    ``district_county_id`` (#2927) narrows to special districts listed in that county (``county_jurisdiction_id``,
    the county of the district's mailing address), so it returns districts only, like a function filter.

    Special districts (#2873) live in public.special_districts, not jurisdictions, until #2880. They are read
    when the 'special_district' level is selected or a district function filter is given (district_functions =
    Census function codes such as '24' fire, '52' libraries); a function filter returns districts only.
    
    Args:
        query: Search text (jurisdiction name)
        state: Filter by state code (e.g., 'MA') or full name (e.g., 'Massachusetts')
        city: Filter by city name  
        jurisdiction_levels: Filter by types (city, county, town, school_district, etc.)
        limit: Max results
        offset: Pagination offset
        min_population: Keep places with at least this many people (#4145). Places with no population on record, which
            include every town and special district, are left out.
        has_website: Keep places with a website on record (#4145)
        name_starts: The words are a name still being typed (#5568)
        zip_code, place_ids: The ZIP typed and its places (#5568); they replace the words

    Returns:
        List of SearchResult objects
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)
    
    try:
        pool = await get_db_pool()

        branches, params = await _jurisdiction_branches_served(
            pool, query, state, city, jurisdiction_levels, geoid, district_functions, district_county_id,
            min_population, has_website, name_starts=name_starts, place_ids=place_ids,
        )
        if not branches:
            return []
        param_idx = len(params) + 1
        # Places that match the words equally well: governments first, then the largest (#5568). A list with no words
        # stays in name order.
        ties = f"area_rank, {_SIZE_AMONG_NAMESAKES} DESC NULLS LAST, " if query and query.strip() else ""

        sql = f"""
            SELECT * FROM ({" UNION ALL ".join(branches)}) r
            ORDER BY score DESC, tracked_rank, {ties}name ASC, jurisdiction_id  -- the id keeps pages from repeating a name
            LIMIT ${param_idx}
            OFFSET ${param_idx + 1}
        """

        # Add limit and offset
        params.append(limit)
        params.append(offset)

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
            counties = await _place_counties(
                conn, [row['geoid'] for row in rows if row['geoid'] and not row['county'] and row['type'] in ('city', 'town')])

            results = []
            for row in rows:
                jurisdiction_label = row['type'].replace('_', ' ').title()
                is_district = row['type'] == 'special_district'
                if is_district and row['district_function']:
                    jurisdiction_label = f"Special District · {row['district_function']}"

                results.append(SearchResult(
                    result_type='jurisdiction',
                    title=row['name'],
                    subtitle=f"{jurisdiction_label}",
                    description=f"{jurisdiction_label} in {row['state']}" + (f" • Pop: {row['population']:,}" if row['population'] else "")
                    + (f" • Also called {row['matched_nickname']}" if row.get('matched_nickname') else "")
                    + (f" • In ZIP code {zip_code}" if zip_code else ""),
                    # A district has no page yet (#2880): link its own website, or nothing.
                    # A place with a geoid opens its front page (#646, #4324, as Places' chips do); without one,
                    # the Places browser searched for its name. /jurisdictions/{geoid} has no route.
                    url=(row['website_url'] if is_district
                         else f"/jurisdiction/{quote(str(row['geoid']), safe='')}" if row['geoid']
                         else f"/jurisdictions?q={quote(str(row['name'] or ''), safe='')}"),
                    score=float(row.get('score', 1.0)) if query else 1.0,
                    metadata={
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'geoid': row['geoid'],
                        'jurisdiction_id': row['jurisdiction_id'],
                        'type': row['type'],
                        'county': row['county'] or counties.get(row['geoid']),
                        'population': row['population'],
                        'website': row['website_url'],
                        'district_function_code': row['district_function_code'],
                        'district_function': row['district_function'],
                        'is_tracked': row['is_tracked'],
                        # #4425: the Wikidata nickname the words matched, when they matched one.
                        'nickname': row.get('matched_nickname'),
                        # #5568: the ZIP typed, when the place was found by it.
                        'zip_code': zip_code,
                        # False for a community or a Census area with no government of its own; None when not known (#5568).
                        'is_government': row.get('is_government'),
                        # The row is no place of its own: a Census area, or a second row for a government of the same name.
                        'stands_in': bool(row.get('area_rank')),
                        # The Census's word for what the place is: '43' town, '47' village… (townSuggestions.ts names them).
                        'lsad': row.get('lsad'),
                    }
                ))
            
            logger.info(f"🏛️  PostgreSQL jurisdictions search: {len(results)} results")
            return results
            
    except Exception as e:
        logger.error(f"PostgreSQL jurisdictions search error: {e}")
        return []


async def count_jurisdictions_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_levels: Optional[List[str]] = None,
    geoid: Optional[str] = None,
    district_functions: Optional[List[str]] = None,
    district_county_id: Optional[str] = None,
    min_population: Optional[int] = None,
    has_website: bool = False,
    name_starts: bool = False,
    zip_code: Optional[str] = None,
    place_ids: Optional[List[str]] = None,
) -> int:
    """How many rows ``search_jurisdictions_pg`` matches with the same filters (#4145). Raises when the query fails."""
    pool = await get_db_pool()
    branches, params = await _jurisdiction_branches_served(
        pool, query, normalize_state_input(state), city, jurisdiction_levels, geoid, district_functions,
        district_county_id, min_population, has_website, name_starts=name_starts, place_ids=place_ids,
    )
    if not branches:
        return 0
    async with pool.acquire() as conn:
        return int(await conn.fetchval(f"SELECT count(*) FROM ({' UNION ALL '.join(branches)}) r", *params) or 0)


async def search_persons_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
) -> List[SearchResult]:
    """
    Search people using PostgreSQL, backed by the MDM person master (mdm_person).

    - Deduplicates to one result per RESOLVED person (master_person_id), picking
      the best source occurrence.
    - Matches names with trigram similarity (typo-tolerant; uses the GIN
      gin_trgm_ops index on mdm_person.full_name, declared in the model's
      dbt `indexes` config under a generated name, #935).
    - Joins mdm_bridge_person_organization for the person's top org / title.

    Location scoping (city / jurisdiction_id) goes through the MDM
    person<->jurisdiction bridge (mdm_bridge_person_jurisdiction), keyed on
    p.person_uid — the same allocation pattern used for orgs:
      - jurisdiction_id -> EXISTS on that exact jurisdiction_id.
      - city (+ state) -> resolve to the city/town jurisdiction(s) and keep persons
        bridged to one of them.
    The existing state filter (direct p.state_code) and the org-name anti-join are
    preserved.

    Replaces the retired `contact` table feed (which no longer exists).

    Args:
        query: Search text (person name)
        state: Filter by state code ('MA') or full name ('Massachusetts')
        city: Filter by city name (resolved to a city/town jurisdiction via the bridge)
        jurisdiction_id: Exact jurisdiction scope (city, county, or state) via the bridge
        limit: Max results

    Returns:
        List of SearchResult objects (result_type='person')
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_clauses = []
        params = []
        idx = 1

        if state:
            where_clauses.append(f"p.state_code = ${idx}")
            params.append(state.upper())
            idx += 1

        # Location scope via the MDM person<->jurisdiction bridge, keyed on
        # p.person_uid (mdm_person's true PK). Mirrors the org bridge filter.
        if jurisdiction_id:
            where_clauses.append(
                f"EXISTS (SELECT 1 FROM mdm_bridge_person_jurisdiction bj "
                f"WHERE bj.person_uid = p.person_uid "
                f"AND bj.jurisdiction_id = ${idx})"
            )
            params.append(jurisdiction_id)
            idx += 1
        elif city:
            city_pred = (
                f"p.person_uid IN ("
                f"SELECT bj.person_uid FROM mdm_bridge_person_jurisdiction bj "
                f"JOIN jurisdictions j ON j.jurisdiction_id = bj.jurisdiction_id "
                f"WHERE lower(j.name) = lower(${idx}) "
                f"AND j.jurisdiction_type IN ('city','town')"
            )
            params.append(city.strip())
            idx += 1
            if state:
                city_pred += f" AND j.state_code = ${idx}"
                params.append(state.upper())
                idx += 1
            city_pred += ")"
            where_clauses.append(city_pred)

        # A 1-char name query is all noise and matches millions; skip the work
        # (the per-keystroke typeahead starts firing useful results at 2 chars).
        if query and query.strip() and len(query.strip()) < 2 and not state:
            return []

        has_query = bool(query and query.strip())
        if has_query:
            q = query.strip()
            params.append(f"%{q}%")
            like_idx = idx
            idx += 1
            params.append(q)
            sim_idx = idx
            idx += 1
            where_clauses.append(f"p.full_name ILIKE ${like_idx}")
            sim_select = f"similarity(p.full_name, ${sim_idx}) AS sim"
            # DISTINCT ON requires the partition key first; pick the best
            # occurrence per resolved person.
            inner_order = f"p.master_person_id, similarity(p.full_name, ${sim_idx}) DESC, p.match_confidence DESC NULLS LAST"
            outer_order = "sim DESC NULLS LAST, full_name ASC"
        else:
            sim_select = "0::real AS sim"
            inner_order = "p.master_person_id"
            outer_order = "full_name ASC"

        # mdm_person is officer-derived (source_system='bronze_990_officers'), so a
        # chunk of "people" are really organization names that leaked in from the
        # Form 990 officer roster (e.g. "World Resources Institute", "Elias Law
        # Group"). Those belong under
        # Organizations, not People. Drop any candidate whose normalized name is an
        # exact known organization name. name_norm and org_name_norm use the same
        # normalization, so this is precise (a real person like "Bill Center" has no
        # matching org and is kept). Cheap on the typeahead path: it runs only over
        # the trgm-capped candidate set and probes the mdm_organization_org_name_norm_idx.
        where_clauses.append(
            "NOT EXISTS (SELECT 1 FROM mdm_organization o WHERE o.org_name_norm = p.name_norm)"
        )

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        # limit/offset params are shared by both branches (#5018)
        limit_idx = idx
        params.append(limit)
        offset_idx = idx + 1
        params.append(max(offset, 0))

        base_select = f"""
            p.master_person_id,
            p.person_uid,
            p.source_pk,
            p.full_name,
            p.email,
            p.phone,
            p.city_norm,
            p.state_code,
            {sim_select}"""

        # Org affiliation (top by recency / reported comp). The bridge's
        # officer_person_uid = md5(name_norm|ein) == mdm_person.source_pk for
        # officer-sourced people (person_uid is a *different*, double-hashed key,
        # so we must join on source_pk). Indexed by
        # mdm_bridge_person_organization_officer_uid_idx.
        lateral = """
            LEFT JOIN LATERAL (
                SELECT b.org_name, b.master_org_id, b.title, b.reportable_comp_org,
                       n.ein, n.ntee_description, n.ntee_code,
                       n.gt990_total_revenue, n.gt990_total_assets, n.gt990_source_url
                FROM mdm_bridge_person_organization b
                LEFT JOIN mdm_organization_nonprofit n
                    ON n.master_org_id = b.master_org_id
                WHERE b.officer_person_uid = d.source_pk
                ORDER BY tax_year DESC NULLS LAST, reportable_comp_org DESC NULLS LAST
                LIMIT 1
            ) o ON TRUE"""

        if has_query:
            # A bare substring like '%jo%' matches ~900k of the 13.8M people, and
            # ranking/deduping that whole set takes ~20s — fatal for per-keystroke
            # typeahead. Cap the candidate scan first (the trgm GIN index lets the
            # ILIKE fill the cap fast); we then dedup+rank only those. Selective
            # queries ("john bowyer" -> 3 rows) never hit the cap.
            sql = f"""
                SELECT d.*, o.org_name, o.master_org_id, o.title, o.reportable_comp_org,
                       o.ein, o.ntee_description, o.ntee_code,
                       o.gt990_total_revenue, o.gt990_total_assets, o.gt990_source_url
                FROM (
                    SELECT * FROM (
                        SELECT DISTINCT ON (p.master_person_id)
                            {base_select}
                        FROM (
                            SELECT master_person_id, person_uid, source_pk, full_name,
                                   email, phone, city_norm, state_code, match_confidence
                            FROM mdm_person p
                            WHERE {where_sql}
                            LIMIT {PERSON_CANDIDATE_CAP}
                        ) p
                        ORDER BY {inner_order}
                    ) dd
                    ORDER BY {outer_order}
                    LIMIT ${limit_idx} OFFSET ${offset_idx}
                ) d
                {lateral}
                ORDER BY {outer_order}
            """
        else:
            # Browse (no name query): cap the candidate scan FIRST so a city filter
            # that resolves to tens of thousands of person<->jurisdiction bridge rows
            # (e.g. Tuscaloosa ~29k) can't force a full materialize + on-disk sort for
            # a 20-row page. Without the cap, `DISTINCT ON ... ORDER BY master_person_id
            # LIMIT 20` builds every matching row and external-merge sorts it (~1.1s,
            # spills to disk) because the `person_uid IN (bridge)` filter isn't aligned
            # with the master_person_id sort order. The inner LIMIT lets Postgres stop
            # after PERSON_CANDIDATE_CAP matched rows; we then dedup those to distinct
            # people. Browse is unranked, so capping only affects *which* arbitrary page
            # of people shows, not correctness.
            sql = f"""
                SELECT d.*, o.org_name, o.master_org_id, o.title, o.reportable_comp_org,
                       o.ein, o.ntee_description, o.ntee_code,
                       o.gt990_total_revenue, o.gt990_total_assets, o.gt990_source_url
                FROM (
                    SELECT DISTINCT ON (p.master_person_id)
                        {base_select}
                    FROM (
                        SELECT master_person_id, person_uid, source_pk, full_name,
                               email, phone, city_norm, state_code, match_confidence
                        FROM mdm_person p
                        WHERE {where_sql}
                        LIMIT {PERSON_CANDIDATE_CAP}
                    ) p
                    ORDER BY p.master_person_id
                    LIMIT ${limit_idx} OFFSET ${offset_idx}
                ) d
                {lateral}
                ORDER BY {outer_order}
            """

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                name = row['full_name'] or 'Unknown'
                org = row['org_name']
                org_display = org if org else 'No known organization'
                title = format_title(row['title']) if row['title'] else 'Person'
                # Title-case the (lowercased) city and expand the 2-letter code
                # to the full state name ("boston", "MA" -> "Boston,
                # Massachusetts"). Raw values stay in metadata below.
                _p_city = (row['city_norm'] or '').strip()
                _p_city_display = _p_city.title() if _p_city else ''
                _p_code = row['state_code'] or ''
                _p_state_display = _STATE_CODE_TO_NAME.get(_p_code, _p_code)
                location = ", ".join(p for p in (_p_city_display, _p_state_display) if p)

                # Key the detail URL on person_uid (the true unique PK), NOT
                # master_person_id. The MDM resolved-entity id badly over-merges
                # (one master_person_id can blob together 50+ unrelated people in
                # the same city), so it does not identify the person the user
                # clicked. person_uid is one row per real source occurrence.
                # When person_uid is null there is no key that resolves to this
                # exact person, so emit no url — a name slug would just 404.
                person_uid = row['person_uid']
                person_url = f"/person/{quote(str(person_uid), safe='')}" if person_uid else None

                results.append(SearchResult(
                    result_type='person',
                    title=name,
                    subtitle=f"{title} - {org_display}" if org else title,
                    description=f"Person in {location}" if location else 'Person',
                    url=person_url,
                    score=float(row['sim']) if row['sim'] is not None else 1.0,
                    metadata={
                        'name': name,
                        'master_person_id': row['master_person_id'],
                        'title': row['title'],
                        'organization': org_display,
                        'master_org_id': row['master_org_id'],
                        'state': row['state_code'],
                        'state_code': row['state_code'],
                        'city': row['city_norm'],
                        'compensation': row['reportable_comp_org'],
                        'email': row['email'],
                        'phone': row['phone'],
                        'ein': row['ein'],
                        'cause': row['ntee_description'],
                        'ntee_code': row['ntee_code'],
                        'total_revenue': float(row['gt990_total_revenue']) if row['gt990_total_revenue'] is not None else None,
                        'total_assets': float(row['gt990_total_assets']) if row['gt990_total_assets'] is not None else None,
                        'filing_url': row['gt990_source_url'],
                    }
                ))

            logger.info(f"👤 PostgreSQL person search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL person search error: {e}")
        return []


# NOTE: the former `search_contacts_pg = search_persons_pg` back-compat alias was
# removed — there were no callers, and the "contacts" naming is retired in favor
# of the two distinct categories: "persons" (mdm_person, search_persons_pg) and
# "leaders" (contact_official, search_officials_pg).


# Officials search (contact_official ~34k rows): cap how many ILIKE/trgm
# candidates we rank so a broad title term (e.g. "Council Member" matches
# thousands) can't degrade the typeahead. The pg_trgm GIN indexes on full_name
# and title fill the cap fast; selective queries return far fewer.
OFFICIAL_CANDIDATE_CAP = 2000


async def search_officials_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    county_fips: Optional[str] = None,
) -> List[SearchResult]:
    """
    Search elected/appointed officials, backed by the contact_official mart.

    Replaces the retired gold parquet officials feed
    (data/gold/states/<ST>/contact_official.parquet, consolidated
    data/gold/contact_official.parquet). Reads ONLY the public schema — no parquet,
    no DuckDB.

    Title-aware: the query is matched against BOTH full_name AND title, so "Mayor"
    returns every mayor (optionally narrowed by state) while a name query still
    returns the person. Ranking, highest first:
        1. exact / prefix name match
        2. title match (exact > prefix > substring)
        3. jurisdiction substring match
        4. trigram name similarity (typo tolerance)
    Both ILIKE branches ride the pg_trgm GIN indexes on full_name and title.

    is_current officials sort ahead of historical ones.

    These are government officials — they surface in the unified search under the
    dedicated **"leaders"** category (result_type='leader'), distinct from the
    "persons" category (real people from mdm_person via search_persons_pg).

    Args:
        query: Search text (matched against full_name AND title; jurisdiction too)
        state: Filter by state code ('AL') or full name ('Alabama')
        city: Filter by city name (substring-matched against contact_official.jurisdiction)
        limit: Max results

    Returns:
        List of SearchResult objects (result_type='leader')
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    has_query = bool(query and query.strip())
    q = query.strip() if has_query else ""

    # A 1-char query is all noise (matches the whole table); mirror the persons
    # search early-return so the per-keystroke typeahead only fires at >=2 chars.
    # When a state, city, or county scope is supplied we still allow a bare browse.
    use_county = bool(county_fips and county_fips.strip())
    if has_query and len(q) < 2 and not state and not city and not use_county:
        return []

    try:
        pool = await get_db_pool()

        where_clauses: List[str] = []
        params: List = []
        idx = 1

        if state:
            where_clauses.append(f"state_code = ${idx}")
            params.append(state.upper())
            idx += 1

        # Additive city scope: contact_official.jurisdiction holds the place name
        # (e.g. "Tuscaloosa"); a substring ILIKE keeps officials for that city.
        # Bound as a parameter ($N) like every other predicate here — no string
        # interpolation of user input.
        # county_fips SUPERSEDES city: widen to ANY of the county's city/town names
        # (ILIKE-matched as before), still excluding county-level rows. Passed as a
        # single text[] of '%name%' patterns; `jurisdiction ILIKE ANY($n)` is valid
        # Postgres. Unresolvable county -> FALSE (match nothing).
        if county_fips and county_fips.strip():
            _county_names = await resolve_county_city_names(county_fips)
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
            # A city filter must not leak COUNTY officials: a bare
            # ILIKE '%Tuscaloosa%' also matches "Tuscaloosa County". Keep the
            # substring match on the city name but exclude county-level
            # jurisdictions so /search?city=Tuscaloosa returns city offices only.
            where_clauses.append(
                f"(jurisdiction ILIKE ${idx} AND jurisdiction NOT ILIKE '%county%')"
            )
            params.append(f"%{city.strip()}%")
            idx += 1

        if has_query:
            # Whole-word matching (#4634) prevents "oral health" from matching
            # inside "Behavioral Health". Keep like_pattern(q) as a pg_trgm GIN
            # prefilter and strip quotes so quoted searches work cleanly.
            q_clean = q.replace(chr(34), '').strip()
            params.append(like_pattern(q))
            like_idx = idx
            idx += 1
            params.append(q_clean)
            term_idx = idx
            idx += 1
            params.append(f"{q_clean}%")
            prefix_idx = idx
            idx += 1
            params.append(word_pattern(q))
            word_idx = idx
            idx += 1

            # Match if the term hits the name, the title, OR the jurisdiction as whole words.
            where_clauses.append(
                f"((full_name ILIKE ${like_idx} AND full_name ~* ${word_idx}) "
                f"OR (title ILIKE ${like_idx} AND title ~* ${word_idx}) "
                f"OR (jurisdiction ILIKE ${like_idx} AND jurisdiction ~* ${word_idx}))"
            )

            # Composite relevance score. Name match dominates, then title, then
            # jurisdiction, with a trigram tail for typo tolerance.
            score_select = f"""(
                CASE
                    WHEN LOWER(full_name) = LOWER(${term_idx}) THEN 5.0
                    WHEN full_name ILIKE ${prefix_idx} THEN 4.0
                    WHEN full_name ~* ${word_idx} THEN 3.0
                    ELSE 0.0
                END
                + CASE
                    WHEN LOWER(title) = LOWER(${term_idx}) THEN 2.5
                    WHEN title ILIKE ${prefix_idx} THEN 2.0
                    WHEN title ~* ${word_idx} THEN 1.5
                    ELSE 0.0
                END
                + CASE WHEN jurisdiction ~* ${word_idx} THEN 1.0 ELSE 0.0 END
                + similarity(full_name, ${term_idx})
            ) AS score"""
            # is_current first, then composite score, then name.
            order_by = (
                "is_current DESC NULLS LAST, score DESC, full_name ASC"
            )
        else:
            # Browse (state-scoped, no query): current officials, mayors first.
            score_select = """(
                CASE
                    WHEN title ILIKE '%mayor%' THEN 2.0
                    WHEN title ILIKE '%council%' THEN 1.8
                    WHEN title ILIKE '%commission%' THEN 1.7
                    ELSE 1.5
                END
            ) AS score"""
            order_by = "is_current DESC NULLS LAST, score DESC, full_name ASC"

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        limit_idx = idx
        params.append(limit)
        offset_idx = idx + 1
        params.append(max(offset, 0))

        cols = """id, full_name, title, jurisdiction, state_code, state,
                  party, district, office, email, phone, photo_url, is_current"""

        # Inner query caps the candidate scan (trgm GIN fills it fast); the outer
        # select ranks + orders only the capped set, then trims to `limit`/`offset` (#5018).
        sql = f"""
            SELECT {cols}, score
            FROM (
                SELECT {cols}, {score_select}
                FROM contact_official
                WHERE {where_sql}
                LIMIT {OFFICIAL_CANDIDATE_CAP}
            ) cand
            ORDER BY {order_by}
            LIMIT ${limit_idx} OFFSET ${offset_idx}
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                name = row["full_name"] or "Unknown"
                title = row["title"] or "Official"
                jurisdiction = row["jurisdiction"]
                state_full = row["state"]
                state_code = row["state_code"]

                # Location: prefer the office's jurisdiction, fall back to state.
                location = jurisdiction or state_full or state_code or ""

                contact_info = []
                if row["email"]:
                    contact_info.append(f"📧 {row['email']}")
                if row["phone"]:
                    contact_info.append(f"📞 {row['phone']}")
                # Description carries NEW info (party, district, contact) rather
                # than repeating the subtitle, which already reads "{title} - {location}".
                desc_parts: list[str] = []
                if row["party"]:
                    desc_parts.append(row["party"])
                if row["district"]:
                    desc_parts.append(row["district"])
                desc_parts.extend(contact_info)
                description = " • ".join(desc_parts) if desc_parts else (location or title)

                results.append(SearchResult(
                    result_type="leader",
                    title=name,
                    subtitle=f"{title} - {location}" if location else title,
                    description=description,
                    # Drill into the shared person-detail route. The id is
                    # contact_official.id (an OCD id containing a '/'), so it is
                    # percent-encoded to stay a single URL segment for the
                    # frontend router; /person/{id:path} falls back to
                    # contact_official when no mdm_person row matches.
                    url=f"/person/{quote(row['id'], safe='')}",
                    score=float(row["score"]) if row["score"] is not None else 1.0,
                    metadata={
                        "id": row["id"],
                        "name": name,
                        "title": title,
                        "jurisdiction": jurisdiction,
                        # Naming contract: expose BOTH state_code and full state.
                        "state": state_full,
                        "state_code": state_code,
                        "party": row["party"],
                        "district": row["district"],
                        "office": row["office"],
                        "email": row["email"],
                        "phone": row["phone"],
                        "photo_url": row["photo_url"],
                        "is_current": row["is_current"],
                        "contact_type": "official",
                        "data_source": "contact_official",
                    },
                ))

            logger.info(f"🏛️  PostgreSQL officials search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL officials search error: {e}")
        return []


async def search_organizations_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    ntee_code: Optional[str] = None,
    ein: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    sort: str = 'relevance',
    county_fips: Optional[str] = None,
    org_types: Optional[List[str]] = None,
) -> List[SearchResult]:
    """
    Search organizations (every searchable org type, #1221) using PostgreSQL.

    ``org_types`` narrows to sub-types from ORG_TYPE_PREDICATES (nonprofit,
    foundation, church, government, company, healthcare, education, political);
    empty means every searchable type. 'other' is never returned.

    Location scoping goes through the MDM org<->jurisdiction bridge
    (mdm_bridge_org_jurisdiction), NOT the org's own free-text city. The bridge
    allocates each org to the city/county/state jurisdiction(s) it operates in, so
    "orgs in Tuscaloosa" returns every city-linked org (~4,535) rather than only
    rows whose stored city string happens to equal "Tuscaloosa".

    - jurisdiction_id (exact city/county/state scope) -> EXISTS over the bridge on
      that jurisdiction_id (preferred, most precise).
    - city (+ state) -> resolve to the matching CITY/TOWN jurisdiction(s) and filter
      orgs whose master_org_id is bridged to one of them.
    - state only (no city/jurisdiction_id) -> direct state_code match (no bridge).

    Args:
        query: Search text (organization name)
        state: Filter by state code (e.g., 'MA') or full name (e.g., 'Massachusetts')
        city: Filter by city name (resolved to a city/town jurisdiction via the bridge)
        ntee_code: Filter by NTEE code prefix
        ein: Exact EIN match
        jurisdiction_id: Exact jurisdiction scope (city, county, or state) via the bridge
        limit: Max results
        offset: Pagination offset
        sort: Sort order (relevance, name-asc, name-desc, revenue-asc, revenue-desc, assets-asc, assets-desc)

    Returns:
        List of SearchResult objects
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)
    
    try:
        pool = await get_db_pool()
        
        # Build WHERE clauses
        where_clauses = []
        params = []
        param_idx = 1
        
        # EIN exact match (highest priority)
        if ein:
            where_clauses.append(f"ein = ${param_idx}")
            params.append(ein.strip())
            param_idx += 1

        # Location scope via the MDM org<->jurisdiction bridge.
        # jurisdiction_id (exact) wins; else city+state resolves to a city/town
        # jurisdiction; else a bare state falls back to a direct state_code match.
        if jurisdiction_id:
            # EXISTS over the bridge for this exact jurisdiction (city/county/state).
            # base.master_org_id is exposed by the inner projection below.
            where_clauses.append(
                f"EXISTS (SELECT 1 FROM mdm_bridge_org_jurisdiction b "
                f"WHERE b.master_org_id = base.master_org_id "
                f"AND b.jurisdiction_id = ${param_idx})"
            )
            params.append(jurisdiction_id)
            param_idx += 1
        elif county_fips and county_fips.strip():
            # county_fips SUPERSEDES city: resolve the county's city/town NAME set
            # and filter orgs bridged to ANY of those city/town jurisdictions.
            # Same bridge subquery as the city branch, widened from `= lower($city)`
            # to `= ANY($names_lower)`. Empty names -> IN(...) naturally returns
            # nothing, so an unresolvable county matches no orgs (never the state).
            _county_names = await resolve_county_city_names(county_fips)
            county_pred = (
                f"base.master_org_id IN ("
                f"SELECT b.master_org_id FROM mdm_bridge_org_jurisdiction b "
                f"JOIN jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id "
                f"WHERE lower(j.name) = ANY(${param_idx}) "
                f"AND j.jurisdiction_type IN ('city','town')"
            )
            params.append([n.lower() for n in _county_names])
            param_idx += 1
            if state:
                county_pred += f" AND j.state_code = ${param_idx}"
                params.append(state.upper())
                param_idx += 1
            county_pred += ")"
            where_clauses.append(county_pred)
        elif city:
            # Resolve the city/town jurisdiction(s) by name (+ state) and filter
            # orgs bridged to one of them. This is what makes "orgs in Tuscaloosa"
            # return the city-linked set, not just stored-city string matches.
            city_pred = (
                f"base.master_org_id IN ("
                f"SELECT b.master_org_id FROM mdm_bridge_org_jurisdiction b "
                f"JOIN jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id "
                f"WHERE lower(j.name) = lower(${param_idx}) "
                f"AND j.jurisdiction_type IN ('city','town')"
            )
            params.append(city.strip())
            param_idx += 1
            if state:
                city_pred += f" AND j.state_code = ${param_idx}"
                params.append(state.upper())
                param_idx += 1
            city_pred += ")"
            where_clauses.append(city_pred)
        elif state:
            # State-only scope: direct state_code match (no bridge needed).
            where_clauses.append(f"state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # Org type: always the searchable set, narrowed to the requested sub-types.
        where_clauses.append(org_type_where(org_types, m='', s=''))

        # NTEE code filter
        if ntee_code:
            where_clauses.append(f"ntee_code LIKE ${param_idx}")
            params.append(f"{ntee_code}%")
            param_idx += 1
        
        # Text search (if no EIN specified)
        q_idx = None
        if query and query.strip() and not ein:
            q_idx = param_idx
            where_clauses.append(f"to_tsvector('english', name) @@ {text_tsquery(query, q_idx)}")
            params.append(query)
            param_idx += 1
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
        
        # Debug logging
        logger.info(f"🔍 Organizations search - WHERE: {where_sql} | PARAMS: {params} | city={city}")
        
        has_text_query = bool(query and query.strip() and not ein)

        if has_text_query and q_idx is not None:
            _org_tsq = text_tsquery(query, q_idx)
            _org_phrase = phrase_boost_sql("to_tsvector('english', name)", query, q_idx)
            _org_rank = f"ts_rank(to_tsvector('english', name), {_org_tsq})"
            relevance_score_sql = f"(CASE WHEN {_org_phrase} = 1 THEN 1.0 ELSE 0.6 END + LEAST({_org_rank}, 0.5)) AS relevance_score"
        else:
            relevance_score_sql = "1.0::float AS relevance_score"

        # Name sorts order by org_name_norm (btree-indexed) rather than org_name so
        # browse is an index scan instead of a 3.6M-row sort. They sort identically
        # to the user (normalized lower-case of the same name).
        if sort == 'name-asc':
            order_by = "org_name_norm ASC"
        elif sort == 'name-desc':
            order_by = "org_name_norm DESC"
        elif sort == 'revenue-asc':
            order_by = "revenue ASC NULLS LAST"
        elif sort == 'revenue-desc':
            order_by = "revenue DESC NULLS LAST"
        elif sort == 'assets-asc':
            order_by = "assets ASC NULLS LAST"
        elif sort == 'assets-desc':
            order_by = "assets DESC NULLS LAST"
        elif has_text_query and q_idx is not None:
            # Exact phrase matches rank above loose ANDed word matches, then ts_rank.
            # Applied only to the capped candidate set (ORG_CANDIDATE_CAP).
            _org_tsv = "to_tsvector('english', name)"
            order_by = (
                f"{phrase_boost_order_sql(_org_tsv, query, q_idx)}"
                f"ts_rank({_org_tsv}, {text_tsquery(query, q_idx)}) DESC, "
                "org_name_norm ASC"
            )
        else:
            order_by = "org_name_norm ASC"

        # Cap the candidate scan for text queries only (browse/exact-filter modes
        # ride the org_name_norm index and need the full ordered scan).
        cap_sql = f"LIMIT {ORG_CANDIDATE_CAP}" if has_text_query else ""
        if not has_text_query and org_types and set(org_types) <= RARE_ORG_TYPES:
            cap_sql = "OFFSET 0"  # optimization fence: filter first, then sort (see RARE_ORG_TYPES)

        # Org identity/location now come from the golden master (mdm_organization);
        # nonprofit financial/NTEE/990 detail from the mdm_organization_nonprofit
        # satellite. The CTE re-exposes the same column names the WHERE/ORDER BY
        # builders above reference (name, city, state_code, ntee_code, revenue, ...).
        # county lives in the address layer (not the org master) -> NULL here.
        # Inner `cand` does the join + filters + (text-query) candidate cap with a
        # CHEAP column projection only. The expensive display derivations — INITCAP
        # on city and the 50-branch state-name CASE — run in the OUTER select, over
        # at most a page (browse) or the capped candidate set, never over the full
        # 3.6M-row join. (Computing them below the cap was what made a named-CTE
        # version 15s+ for a common word.) `cand` re-exposes the alias names the
        # WHERE/ORDER BY builders reference (name, city, state_code, ntee_code, ...).
        sql = f"""
            SELECT
                master_org_id,
                ein,
                name,
                INITCAP(city) AS city,
                state_code,
                {_STATE_NAME_CASE} AS state,
                NULL::text AS county,
                org_type, org_subtype,
                ntee_code, ntee_description, revenue, assets, income, tax_period,
                gt990_tax_year, gt990_total_revenue, gt990_total_expenses,
                gt990_total_assets, gt990_mission, has_gt990_data,
                {relevance_score_sql}
            FROM (
                -- `base` does cheap column renames so the WHERE/cap can reference
                -- the builder alias names (name, city, ...); it has no LIMIT so
                -- Postgres flattens it into the filter+cap, letting the FTS GIN
                -- index drive and the cap stop the scan early.
                SELECT * FROM (
                    SELECT
                        m.master_org_id,
                        s.ein,
                        m.org_name AS name,
                        m.org_name_norm,
                        m.city_norm AS city,
                        m.state_code,
                        m.org_type,
                        m.org_subtype,
                        s.foundation_code,
                        s.ntee_code,
                        s.ntee_description,
                        s.revenue,
                        s.assets,
                        s.income,
                        s.tax_period,
                        s.gt990_tax_year,
                        s.gt990_total_revenue,
                        s.gt990_total_expenses,
                        s.gt990_total_assets,
                        s.gt990_mission,
                        s.has_gt990_data
                    FROM mdm_organization m
                    -- LEFT JOIN: only nonprofits carry the satellite; churches,
                    -- government bodies, companies... are org-master-only (#1221).
                    LEFT JOIN mdm_organization_nonprofit s USING (master_org_id)
                ) base
                WHERE {where_sql}
                {cap_sql}
            ) cand
            ORDER BY {order_by}
            LIMIT ${param_idx}
            OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(offset)
        
        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
            
            results = []
            for row in rows:
                location = f"{row['city']}, {row['state']}" if row['city'] and row['state'] else (row['state'] or '')

                # Prefer real e-filed 990 figures (GivingTuesday datamart) over the
                # IRS BMF proxy; fall back to the BMF amounts when no 990 was matched.
                revenue = row['gt990_total_revenue'] if row['gt990_total_revenue'] is not None else row['revenue']
                assets = row['gt990_total_assets'] if row['gt990_total_assets'] is not None else row['assets']
                expenses = row['gt990_total_expenses']
                mission = row['gt990_mission']

                # Format financials
                financials = []
                if revenue:
                    financials.append(f"Revenue: ${revenue:,}")
                if expenses:
                    financials.append(f"Expenses: ${expenses:,}")
                if assets:
                    financials.append(f"Assets: ${assets:,}")

                # The 990 mission statement is a far better description than the NTEE
                # label; truncate for the card and keep the full text in metadata.
                if mission:
                    description = mission if len(mission) <= 280 else mission[:277] + "..."
                else:
                    description = row['ntee_description'] or ORG_TYPE_LABELS.get(row['org_type'] or '', 'Organization')
                if financials:
                    description += " • " + " • ".join(financials)

                results.append(SearchResult(
                    result_type='organization',
                    title=row['name'],
                    subtitle=location,
                    description=description,
                    # The organization page when the row has a master id (#1015), else the filtered search as before.
                    url=(
                        f"/organizations/{row['master_org_id']}"
                        if row['master_org_id']
                        else f"/search?types=organizations&state={row['state_code']}&ein={row['ein']}"
                    ),
                    score=(
                        float(row['relevance_score'])
                        if 'relevance_score' in row and row['relevance_score'] is not None
                        else 1.0
                    ),
                    metadata={
                        'master_org_id': row['master_org_id'],
                        'ein': row['ein'],
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'city': row['city'],
                        'county': row['county'],
                        'org_type': row['org_type'],
                        'org_subtype': row['org_subtype'],
                        'ntee_code': row['ntee_code'],
                        'ntee_description': row['ntee_description'],
                        'revenue': row['revenue'],
                        'assets': row['assets'],
                        'income': row['income'],
                        'tax_period': row['tax_period'],
                        # GivingTuesday 990 datamart enrichment (real e-filed figures)
                        'mission': mission,
                        'gt990_tax_year': row['gt990_tax_year'],
                        'gt990_total_revenue': row['gt990_total_revenue'],
                        'gt990_total_expenses': row['gt990_total_expenses'],
                        'gt990_total_assets': row['gt990_total_assets'],
                        'has_gt990_data': row['has_gt990_data'],
                    }
                ))
            
            logger.info(f"🏢 PostgreSQL organizations search: {len(results)} results")
            return results
            
    except Exception as e:
        logger.error(f"PostgreSQL organizations search error: {e}")
        return []


async def get_nonprofit_compensation_pg(
    ein: Optional[str] = None,
    state: Optional[str] = None,
    person: Optional[str] = None,
    min_comp: Optional[int] = None,
    limit: int = 25,
    offset: int = 0,
    sort: str = 'comp-desc',
) -> List[dict]:
    """
    Person-level executive/board compensation from the GivingTuesday 990 datamarts.

    Reads organization_nonprofit_compensation (Form 990 Part VII-A enriched
    with Schedule J detail + org context). Returns one record per person-filing.

    Args:
        ein: Exact EIN match (a single organization's people).
        state: Filter by state code or full name.
        person: Case-insensitive substring match on person name.
        min_comp: Minimum reportable compensation from the organization.
        limit/offset: Pagination.
        sort: 'comp-desc' (default), 'comp-asc', or 'name-asc'.
    """
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_clauses: List[str] = []
        params: List = []
        idx = 1
        if ein:
            where_clauses.append(f"ein = ${idx}"); params.append(ein); idx += 1
        if state:
            where_clauses.append(f"state_code = ${idx}"); params.append(state); idx += 1
        if person:
            where_clauses.append(f"person_name ILIKE ${idx}"); params.append(f"%{person}%"); idx += 1
        if min_comp is not None:
            where_clauses.append(f"reportable_comp_org >= ${idx}"); params.append(min_comp); idx += 1
        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        order_by = {
            'comp-asc': "reportable_comp_org ASC NULLS LAST",
            'name-asc': "person_name ASC",
        }.get(sort, "reportable_comp_org DESC NULLS LAST")

        sql = f"""
            SELECT
                ein, tax_year, person_name, title,
                org_name, city, state_code, ntee_code,
                is_officer, is_director_trustee, is_key_employee,
                is_highest_comp, is_former, avg_hours_org,
                reportable_comp_org, reportable_comp_related, other_comp, total_comp,
                has_schedule_j, base_comp_org, bonus_org, deferred_comp_org,
                nontaxable_benefits_org, sch_j_total_comp_org, source_url
            FROM organization_nonprofit_compensation
            WHERE {where_sql}
            ORDER BY {order_by}
            LIMIT ${idx} OFFSET ${idx + 1}
        """
        params.append(limit); params.append(offset)

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
            results = [dict(row) for row in rows]
            logger.info(f"💰 PostgreSQL compensation: {len(results)} records (ein={ein}, state={state})")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL compensation query error: {e}")
        return []


def date_sort_direction(sort: Optional[str]) -> Optional[str]:
    """'DESC' / 'ASC' for a date sort (#1009), else None (keep the type's relevance order)."""
    s = (sort or '').lower()
    if s in ('date_desc', 'newest', 'date'):
        return 'DESC'
    if s in ('date_asc', 'oldest'):
        return 'ASC'
    return None


# A search's date range (#4268): first day, last day, both included, either left open.
DateRange = Tuple[Optional[date], Optional[date]]

# event_meeting keeps its date as text, and some rows say 'unknown': only a real ISO date counts.
MEETING_DAY = "(CASE WHEN {m}.meeting_date ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}' THEN left({m}.meeting_date, 10) END)"
# A decision's day, as its result shows it: the event's date, else the meeting's.
DECISION_DAY = (
    "(CASE WHEN COALESCE(NULLIF({m}.event_date, ''), NULLIF({m}.meeting_date, '')) "
    "~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}' "
    "THEN left(COALESCE(NULLIF({m}.event_date, ''), NULLIF({m}.meeting_date, '')), 10) END)"
)


def date_range_where(
    col: str, dates: Optional[DateRange], params: List[Any], *, iso_text: bool = False
) -> List[str]:
    """The WHERE clauses that keep ``col`` inside ``dates`` (#4268). Adds its values to ``params``; none without a range.

    A row with no date never matches. ``iso_text`` is for a column that holds 'YYYY-MM-DD' as text, which sorts as dates do.
    """
    out: List[str] = []
    for op, day in zip((">=", "<="), dates or ()):
        if day is not None:
            params.append(day.isoformat() if iso_text else day)
            out.append(f"{col} {op} ${len(params)}::{'text' if iso_text else 'date'}")
    return out


def text_day(col: str, has_match: bool) -> str:
    """The date column of a table of long texts, as a date range compares it (#4268).

    With words to match, ``+ 0`` keeps Postgres off the date index. It would otherwise take the state's rows in the range
    and parse each whole transcript for the words (58 s for "zoning" in Texas, against 0.5 s through the text index).
    """
    return f"({col} + 0)" if has_match else col


def decision_date_exists(dates: Optional[DateRange], params: List[Any], event_col: str) -> List[str]:
    """Keeps a decision, or a bill named at a meeting, by the date of its meeting (``event_col`` is its c1_event_id)."""
    inner = date_range_where(DECISION_DAY.format(m="dm_day"), dates, params, iso_text=True)
    if not inner:
        return []
    return [
        f"EXISTS (SELECT 1 FROM event_meeting dm_day WHERE dm_day.c1_event_id = {event_col} AND {' AND '.join(inner)})"
    ]


def meeting_body_exists(video_col: str, body_idx: int) -> str:
    """EXISTS predicate: the meeting keyed by ``video_col`` was held by the body type in ``$body_idx`` (#2822).

    Reads the served ``public.meeting_body_type`` view by its ``video_id`` key. Only added when a
    ``body_type`` is requested, so an unfiltered search never touches the view.
    """
    return (
        f"EXISTS (SELECT 1 FROM meeting_body_type bt WHERE bt.video_id = {video_col} "
        f"AND bt.body_type = ${body_idx})"
    )


# One meeting, one result (#3271). public.meeting_source_map gives every copy of a meeting (a YouTube video, a
# platform's captions, an Open Publica meeting 'openpublica:<id>', an archive.org recording 'ia:<identifier>', #5700) the
# meeting_key of its main copy (#3218). These fragments look the key up for Open Publica and archive.org rows only (two YouTube
# videos of one meeting, #3272, are each listed: a "Part 2" is another recording): one primary-key probe per such row, never
# a scan of the map. Every other row is its own key.
_COPY_PREFIXES = "'{openpublica:%,ia:%}'::text[]"


def meeting_key_sql(video_col: str, keyed: bool = True) -> str:
    """SQL expression: the meeting_key of the copy in ``video_col`` (the column itself when ``keyed`` is False)."""
    if not keyed:
        return video_col
    return (
        f"CASE WHEN {video_col} LIKE ANY ({_COPY_PREFIXES}) THEN COALESCE("
        f"(SELECT k.meeting_key FROM meeting_source_map k WHERE k.source_id = {video_col}), {video_col}) "
        f"ELSE {video_col} END"
    )


def not_copy_of_sql(video_col: str, main_table: str) -> str:
    """Predicate: ``video_col`` is not an Open Publica or archive.org copy of a meeting whose main copy is in ``main_table``.

    ``main_table`` is ``event_meeting`` (the analysed meeting is listed instead) or ``event_documents`` (the main
    copy's transcript is listed instead). Probes the map and the table's ``video_id`` index, for those rows only.

    Copies of analysed meetings are few (161 on 2026-12-16), so they are looked up once for the whole query (#4140):
    probing per row scanned ``event_meeting`` 1,549 times for "data centers".
    """
    if main_table == "event_meeting":
        return (
            f"({video_col} NOT LIKE ALL ({_COPY_PREFIXES}) OR {video_col} NOT IN (SELECT k.source_id "
            "FROM meeting_source_map k JOIN event_meeting mk ON mk.video_id = k.meeting_key "
            "WHERE k.meeting_key <> k.source_id))"
        )
    return (
        f"({video_col} NOT LIKE ALL ({_COPY_PREFIXES}) OR NOT EXISTS (SELECT 1 FROM meeting_source_map k "
        f"JOIN {main_table} mk ON mk.video_id = k.meeting_key "
        f"WHERE k.source_id = {video_col} AND k.meeting_key <> k.source_id))"
    )


def is_missing_meeting_source_map(err: BaseException) -> bool:
    """True when a query failed only because ``meeting_source_map`` isn't published on this database."""
    return isinstance(err, asyncpg.exceptions.UndefinedTableError) and "meeting_source_map" in str(err)


async def attach_meeting_body_fields(conn: Any, video_ids: List[str]) -> Dict[str, Dict[str, Optional[str]]]:
    """{video_id: {body_type, body_type_label}} for one page of meeting results (primary-key lookup).

    Best effort: if the view is not deployed yet the meetings simply carry no body (null fields).
    """
    ids = sorted({v for v in video_ids if v})
    if not ids:
        return {}
    try:
        rows = await conn.fetch(
            "SELECT video_id, body_type, body_type_label FROM meeting_body_type WHERE video_id = ANY($1::text[])",
            ids,
        )
    except Exception as e:  # noqa: BLE001 — body fields are optional decoration
        logger.warning("meeting_body_type lookup skipped: {}", e)
        return {}
    return {r["video_id"]: {"body_type": r["body_type"], "body_type_label": r["body_type_label"]} for r in rows}


_ORG_SPELLING_SEED = Path(__file__).resolve().parents[2] / "dbt_project" / "seeds" / "organization_spelling.csv"
_SINGLE_QUOTED_PHRASE_RE = re.compile(r'^"([^"]+)"$')


def _normalize_phrase(text: str) -> str:
    return " ".join(text.replace('"', "").lower().split())


@lru_cache(maxsize=1)
def _organization_spelling_groups() -> dict[str, tuple[str, ...]]:
    """Load hand-curated organization spellings from dbt_project/seeds/organization_spelling.csv (#4366).

    Every canonical key and each of its verified alternate spellings maps to the
    same ordered tuple of phrases, so searching any known spelling finds them all.
    Never guesses spellings at search time.
    """
    if not _ORG_SPELLING_SEED.exists():
        return {}
    by_key: dict[str, list[str]] = {}
    with _ORG_SPELLING_SEED.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = _normalize_phrase(row.get("organization_key") or "")
            spelling = _normalize_phrase(row.get("spelling") or "")
            evidence = (row.get("evidence_url") or "").strip()
            if not (key and spelling and evidence):
                continue
            terms = by_key.setdefault(key, [key])
            if spelling not in terms:
                terms.append(spelling)
    lookup: dict[str, tuple[str, ...]] = {}
    for key, terms in by_key.items():
        group = tuple(terms)
        for term in group:
            lookup[term] = group
    return lookup


def expand_phrase_spellings(q: str) -> str:
    """Expand a single quoted organization name to its curated seed spellings for ``websearch_to_tsquery`` (#4366).

    Unquoted queries, multi-part queries, and names absent from ``organization_spelling.csv`` are returned unchanged.
    """
    m = _SINGLE_QUOTED_PHRASE_RE.match(q.strip())
    if not m:
        return q
    group = _organization_spelling_groups().get(_normalize_phrase(m.group(1)))
    if not group or len(group) < 2:
        return q
    return " or ".join(f'"{term}"' for term in group)


def is_phrase_query(q: str | None) -> bool:
    """A search with words in double quotes (#4366): those words must appear together, in order."""
    return bool(q) and '"' in q


def text_tsquery(q: str | None, idx: int) -> str:
    """The tsquery for the reader's words at ``$idx`` (#4366).

    Words in double quotes (``"delta dental"``) are a phrase: ``websearch_to_tsquery`` matches them whole and in order,
    so "CareJourney" doesn't match "care journey". Without quotes nothing changes: ``plainto_tsquery``, every word, any
    order (and "or" or a leading "-" keep no special meaning).
    """
    fn = "websearch_to_tsquery" if is_phrase_query(q) else "plainto_tsquery"
    return f"{fn}('english', ${idx})"


def phrase_boost_sql(tsv_expr: str, q: str | None, idx: int) -> str:
    """1 when ``tsv_expr`` contains the query words as an exact adjacent phrase, else 0.

    Returns ``0`` for single-word queries so there is no extra work when phrase order
    cannot distinguish results. For multi-word queries (quoted or unquoted), callers put
    this ahead of ``ts_rank`` so exact phrase matches rank above loose ANDed words.
    """
    if not q or len(q.replace(chr(34), " ").split()) < 2:
        return "0"
    return f"(CASE WHEN {tsv_expr} @@ phraseto_tsquery('english', ${idx}) THEN 1 ELSE 0 END)"


def phrase_boost_order_sql(tsv_expr: str, q: str | None, idx: int) -> str:
    """ORDER BY prefix boosting exact phrases for multi-word queries; '' for single-word.

    Never emit bare ``0 DESC`` in PostgreSQL ORDER BY (Postgres parses bare integers
    as column positions and raises ``ORDER BY position 0 is not in select list``).
    """
    boost = phrase_boost_sql(tsv_expr, q, idx)
    return "" if boost == "0" else f"{boost} DESC, "


def like_pattern(q: str) -> str:
    """``%q%`` for the ILIKE legs, without the quote marks, which no title holds (#4366)."""
    return f"%{q.replace(chr(34), '').strip()}%"


def transcript_rows_sql(like_idx: Optional[int], fts_idx: Optional[int], phrase: bool = False) -> str:
    """FROM item ``ed``: the transcripts that match the query in their title or their text (#4140).

    The two conditions are looked up apart, never written as one ``OR``. The title's trigram index only narrows to
    pages, so an ``OR`` makes Postgres re-check both conditions on those pages, which parses whole transcripts. A
    transcript that matches both ways comes back twice: callers count or keep distinct meetings. Without a query it is
    the plain table.
    """
    if not (like_idx and fts_idx):
        return "event_documents ed"
    return (
        f"(SELECT * FROM event_documents t WHERE t.event_title ILIKE ${like_idx} "
        "UNION ALL "
        "SELECT * FROM event_documents b "
        f"WHERE to_tsvector('english', b.content) @@ "
        f"{'websearch_to_tsquery' if phrase else 'plainto_tsquery'}('english', ${fts_idx})) ed"
    )


def meeting_passage_where(
    *,
    match_sql: Optional[str],
    state_idx: Optional[int],
    city_idx: Optional[int],
    use_county: bool,
    county_names_lower_idx: Optional[int],
    body_idx: Optional[int] = None,
    date_where: Sequence[str] = (),
) -> Optional[str]:
    """WHERE for the meeting-passage leg of meeting search (#1007), or None when it doesn't apply.

    ``data_center_meeting_mention`` holds verbatim transcript passages (one row per passage, alias ``dm``).
    It is on the serving copy even where the transcripts (``event_documents``) are not (Neon's size cap),
    so these meetings stay findable there. Only with a query or topic (``match_sql`` is the tsquery
    expression): the leg exists to surface a matched passage, never for a plain browse. Videos already
    returned by the analyzed or transcript legs are left out.
    """
    if not match_sql:
        return None
    where: List[str] = [f"to_tsvector('english', dm.evidence) @@ {match_sql}"]
    if state_idx:
        where.append(f"dm.state_code = ${state_idx}")
    if use_county:
        where.append(
            f"lower(dm.jurisdiction_name) = ANY(${county_names_lower_idx})" if county_names_lower_idx else "FALSE"
        )
    elif city_idx:
        where.append(f"lower(dm.jurisdiction_name) = lower(${city_idx})")
    if body_idx:
        where.append(meeting_body_exists("dm.video_id", body_idx))
    where.extend(date_where)
    where.append("NOT EXISTS (SELECT 1 FROM event_meeting em3 WHERE em3.video_id = dm.video_id)")
    where.append("NOT EXISTS (SELECT 1 FROM event_documents ed3 WHERE ed3.video_id = dm.video_id)")
    return " AND ".join(where)


def word_pattern(q: str) -> str:
    """The whole query as whole words, for a case-blind ``~*`` match (#4634): "oral health" matches "Oral Health
    Coalition" but not "Behavioral Health". Quote marks are dropped and any run of spaces matches any run."""
    words = [re.sub(r"([\\.^$*+?()\[\]{}|])", r"\\\1", w) for w in q.replace(chr(34), " ").split()]
    body = r"\s+".join(words)
    if not body:
        return "$^"
    start = r"\m" if re.match(r"\w", words[0]) else ""
    end = r"\M" if re.search(r"\w$", words[-1]) else ""
    return f"{start}{body}{end}"


def meeting_relevance_sql(
    alias: str, word_idx: int | None, *, summary: bool, decision_match: str | None = None
) -> str:
    """An analyzed meeting's relevance to the query (#4634), from the ``word_pattern`` parameter at ``word_idx``.

    3 when its title (body name) holds the whole query as whole words, 2 when its AI summary does, 1 when a decision
    taken at it matches (``decision_match``, the tsquery) or the place's name holds the query, else 0: a meeting that
    matched only on part of a word ("oral health" inside "behavioral health") ranks with the transcripts. 0 with no
    query.
    """
    if not word_idx:
        return "0"
    summary_leg = f"WHEN {alias}.meeting_summary ~* ${word_idx} THEN 2 " if summary else ""
    place_leg = f"{alias}.jurisdiction_name ~* ${word_idx} OR {alias}.city ~* ${word_idx}"
    decision_leg = (
        f" OR EXISTS (SELECT 1 FROM event_decision d WHERE d.c1_event_id = {alias}.c1_event_id "
        f"AND d.search_tsv @@ {decision_match})"
        if decision_match
        else ""
    )
    return f"(CASE WHEN {alias}.body_name ~* ${word_idx} THEN 3 {summary_leg}WHEN {place_leg}{decision_leg} THEN 1 ELSE 0 END)"


def meeting_order_sql(date_dir: str | None) -> str:
    """The Meetings order (#1009, #4634): a date sort by date alone; Relevance by ``rel``, analyzed first, newest."""
    if date_dir:
        return f"iso_date {date_dir} NULLS LAST, row_id {date_dir}"
    return "rel DESC, is_analyzed DESC, iso_date DESC NULLS LAST, row_id DESC"


def transcript_pool_order_sql(date_dir: str | None, word_idx: int | None) -> str:
    """How the bounded transcript pool is chosen (#4634). A date sort takes the newest (or oldest) matches. Relevance
    takes the transcripts named for the query first, from any date, then the newest, so an older meeting titled
    "Oral Health Coalition" isn't cut by the pool before it is ordered."""
    by_date = f"ed.event_date {date_dir or 'DESC'} NULLS LAST, ed.event_document_id {date_dir or 'DESC'}"
    if date_dir or not word_idx:
        return by_date
    return f"(ed.event_title ~* ${word_idx}) DESC, {by_date}"


async def search_events_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    topic_tsquery: Optional[str] = None,
    county_fips: Optional[str] = None,
    sort: Optional[str] = None,
    body_type: Optional[str] = None,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """
    Search meetings using PostgreSQL.

    Returns a merged, deduped feed of TWO legs, both surfaced under the
    `meeting` result type:

    1. ANALYZED meetings — `public.event_meeting`, the AI-analyzed meeting mart
       (~6k rows: body name + jurisdiction + summary + video). These have a real
       drilldown page (`/meetings/{event_meeting_id}` -> GET /api/meetings/{id},
       decisions + financial items), so every analyzed result is clickable.
    2. UNANALYZED meetings — orphan transcripts in `public.event_documents`
       (`event_id IS NULL`), i.e. raw transcripts that exist but have not been
       through Gemini analysis yet. Cities like Atlanta have 100s of transcripts
       and 0 analyzed meetings; without this leg their Meetings tab reads empty.
       Zero new Gemini cost — the transcripts already exist on disk/in the mart.

    Dedup: the unanalyzed leg excludes any `video_id` already represented in
    `event_meeting` (NOT EXISTS on video_id), so an analyzed meeting never shows
    twice. Ranking is `is_analyzed DESC` first (analyzed before pending), then
    ISO meeting date DESC, then a stable id tiebreaker. LIMIT/OFFSET are applied
    in SQL across the MERGED set via a UNION ALL + outer wrapper, so single-type
    browse pagination stays correct.

    We intentionally do NOT search the raw `public.event` table (~153k scraped
    rows): those have no transcript, no summary, and no detail page.

    Args:
        query: Search text (meeting body / jurisdiction / summary, and — for the
            unanalyzed leg — the transcript body via to_tsvector('english',
            content)).
        state: Filter by state code ('MA') or full name ('Massachusetts').
        city: Filter by city name (matched against jurisdiction_name / city).
        limit: Max results.
        offset: Rows to skip, for single-type browse pagination.
        body_type: Keep only meetings held by this governing body type (#2822): an EXISTS on
            public.meeting_body_type by video_id in every leg. Absent -> no join at all. Each result's
            metadata carries nullable body_type / body_type_label, looked up by primary key for the page.

    Returns:
        List of SearchResult objects (result_type='meeting').
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        has_query = bool(query and query.strip())
        q = query.strip() if has_query else ""

        # --- Shared parameter bag for the UNION ALL. asyncpg uses positional $n,
        # so we register each value once and reuse its index across both legs.
        params: List[Any] = []

        q_like_idx = q_fts_idx = q_word_idx = None
        if has_query:
            params.append(like_pattern(q))
            q_like_idx = len(params)   # %q% for transcript title ILIKE (ed leg)
            params.append(expand_phrase_spellings(q))
            q_fts_idx = len(params)    # raw q (or curated phrase spellings, #4366) for tsquery (both legs)
            params.append(word_pattern(q))
            q_word_idx = len(params)   # the whole query as whole words, for analyzed leg and relevance (#4634, #4638)

        state_idx = None
        if state:
            params.append(state.upper())
            state_idx = len(params)

        # County broadening SUPERSEDES city: when county_fips is provided we scope
        # the geo legs to the SET of city/town names in that county instead of a
        # single city. Resolve the names once and register them as a single
        # lower-cased text[] array param ($n), reused across both legs. An
        # unresolvable county (empty names) must match NOTHING (FALSE) so it never
        # silently widens to the whole state.
        use_county = bool(county_fips and county_fips.strip())
        county_names_lower_idx = None
        if use_county:
            _county_names = await resolve_county_city_names(county_fips)
            if _county_names:
                params.append([n.lower() for n in _county_names])
                county_names_lower_idx = len(params)

        # City scope only applies when NOT broadening to a county.
        city_idx = None
        if not use_county and city and city.strip():
            params.append(city.strip())
            city_idx = len(params)

        # Civic-topic filter (Advanced): the named topic's OR-tsquery, applied to
        # both legs (meeting text / its decisions, and the transcript body).
        topic_idx = None
        if topic_tsquery:
            params.append(topic_tsquery)
            topic_idx = len(params)

        body_idx = None
        if body_type:
            params.append(body_type)
            body_idx = len(params)

        # ---- Analyzed leg (event_meeting) -------------------------------------
        em_where: List[str] = []
        if has_query:
            # Meetings inherit matches from their child decisions: a meeting's own
            # body/jurisdiction/summary may never mention the term (e.g. "Fluoride"),
            # but a decision taken at that meeting does. OR in an EXISTS over
            # event_decision linked by c1_event_id, using the SAME English-FTS
            # predicate as search_decisions_pg / count_decisions.
            em_where.append(
                f"(em.body_name ~* ${q_word_idx} OR em.jurisdiction_name ~* ${q_word_idx} "
                f"OR em.meeting_summary ~* ${q_word_idx} OR em.city ~* ${q_word_idx} "
                f"OR EXISTS (SELECT 1 FROM event_decision d "
                f"WHERE d.c1_event_id = em.c1_event_id "
                f"AND d.search_tsv @@ {text_tsquery(q, q_fts_idx)}))"
            )
        if state_idx:
            em_where.append(f"em.state_code = ${state_idx}")
        if use_county:
            # Widened to the county's city/town name set (supersedes city).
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
            # Meeting matches the topic if its own body/summary/jurisdiction text
            # does, OR a decision taken at it does (same c1_event_id inheritance as
            # the query leg above).
            em_where.append(
                f"(to_tsvector('english', COALESCE(em.body_name, '') || ' ' "
                f"|| COALESCE(em.meeting_summary, '') || ' ' || COALESCE(em.jurisdiction_name, '')) "
                f"@@ to_tsquery('english', ${topic_idx}) "
                f"OR EXISTS (SELECT 1 FROM event_decision d "
                f"WHERE d.c1_event_id = em.c1_event_id "
                f"AND d.search_tsv @@ to_tsquery('english', ${topic_idx})))"
            )
        if body_idx:
            em_where.append(meeting_body_exists("em.video_id", body_idx))
        em_where.extend(date_range_where(MEETING_DAY.format(m="em"), dates, params, iso_text=True))
        em_where_sql = " AND ".join(em_where) if em_where else "TRUE"

        # ---- Unanalyzed leg (every meeting-video not already analyzed) --------
        # Scope by state_code + exact city name (the view has NO jurisdiction_id),
        # exactly like search_documents_pg. Dedup against analyzed meetings on
        # video_id. NOTE: event_documents may carry multiple rows per video_id
        # (different document_type/source), so DISTINCT ON (video_id) collapses
        # each video to a single representative transcript row.
        # Every event_documents row is a transcribed meeting video; we surface
        # all of them except those already in event_meeting (the NOT EXISTS
        # dedup below). Previously gated on event_id IS NULL, which hid ~99k
        # videos linked to an event but not AI-analyzed.
        # The query itself (title or transcript text) is matched in the FROM item, transcript_rows_sql: the serving
        # copy has no stored content_tsv, so the text is matched on to_tsvector('english', content), which has an index.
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
            ed_where.append(meeting_body_exists("ed.video_id", body_idx))
        ed_where.extend(date_range_where(text_day("ed.event_date", bool(has_query or topic_idx)), dates, params))
        # Dedup: never show a transcript whose video is already an analyzed meeting.
        ed_where.append(
            "NOT EXISTS (SELECT 1 FROM event_meeting em2 WHERE em2.video_id = ed.video_id)"
        )
        ed_where_sql = " AND ".join(ed_where)

        # meeting_date is mostly ISO 'YYYY-MM-DD' text, but ~180 rows carry the
        # literal 'unknown' (and a few are NULL). A bare lexical DESC would float
        # 'unknown' above every real date, so null out anything that isn't an ISO
        # date in the sort key. event_documents.event_date is a real DATE, so just
        # cast to text — no regex guard needed. The id tiebreaker keeps OFFSET
        # paging stable when rows share a date (or are undated).
        em_iso = "(CASE WHEN em.meeting_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' THEN em.meeting_date END)"

        # Bound here, before LIMIT, and only when the passage leg runs: Postgres can't type a value no clause uses.
        dm_dates = date_range_where("dm.meeting_date", dates, params) if (has_query or topic_idx) else []

        # LIMIT/OFFSET apply to the MERGED set so single-type browse paging is
        # correct. Registered AFTER all WHERE params so the $n indices above hold.
        # Cap the LIMIT (and thus the number of rows the OUTER select snippets) at
        # MEETING_RESULT_CAP regardless of the dispatcher's +100 over-fetch — the
        # ts_headline over the unanalyzed leg's 43KB transcripts is the dominant
        # cost and was timing the homepage out. Mirrors DOCUMENT_RESULT_CAP.
        capped_limit = min(limit, MEETING_RESULT_CAP)
        safe_offset = max(offset, 0)
        params.append(capped_limit)
        limit_idx = len(params)
        params.append(safe_offset)
        offset_idx = len(params)

        # Size the unanalyzed-leg candidate pool to at least cover the requested
        # page (offset + capped rows) so paging never runs short, but never scan
        # the whole match set. Inlined as an int literal (never user input).
        # Doubled for a query: a transcript matching in title and text is in the pool twice.
        meeting_pool_size = max(MEETING_CANDIDATE_POOL, safe_offset + capped_limit) * (2 if has_query else 1)
        ed_rows = transcript_rows_sql(q_like_idx, q_fts_idx, is_phrase_query(q))

        # Aligned projection across both legs. `is_analyzed` drives the primary
        # sort; `row_id` is the per-leg stable tiebreaker. Snippet/detoast is
        # deferred to the OUTER select so only the LIMIT/OFFSET window is
        # headlined — never the full 119k-row transcript corpus.
        _hl_opts = (
            "'MaxFragments=2, MinWords=5, MaxWords=18, "
            "StartSel=<mark>, StopSel=</mark>'"
        )
        # The tsquery that explains the match: a free-text query takes precedence,
        # else the named-topic OR-tsquery. None for a plain (unfiltered) browse.
        _match_q = None
        if has_query:
            _match_q = text_tsquery(q, q_fts_idx)
        elif topic_idx:
            _match_q = f"to_tsquery('english', ${topic_idx})"

        dm_where_sql = meeting_passage_where(
            match_sql=_match_q,
            state_idx=state_idx,
            city_idx=city_idx,
            use_county=use_county,
            county_names_lower_idx=county_names_lower_idx,
            body_idx=body_idx,
            date_where=dm_dates,
        )
        # Passage leg snippet: the meeting's matching passages, tags stripped, headlined on the match query.
        _dm_snippet = (
            "(SELECT ts_headline('english', string_agg(regexp_replace(m.evidence, '</?mark>', '', 'g'), ' … ' "
            f"ORDER BY m.passage_index), {_match_q}, {_hl_opts}) "
            "FROM data_center_meeting_mention m WHERE m.video_id = merged.video_id)"
        ) if _match_q else "NULL"

        # Transcript leg: headline the body on the match query (keyword OR topic) so
        # the matched passage is centered and <mark>-wrapped; plain opener otherwise.
        # CRITICAL: detoast `content` (43KB avg, TOASTed) ONLY for the rows in the
        # final LIMIT/OFFSET window, by fetching it back by event_document_id (PK,
        # uniquely indexed) here in the OUTER select. The merged CTE deliberately
        # does NOT carry `content`: a broad term ("water") matches ~72k transcripts,
        # and carrying content into the CTE's sort detoasted EVERY match (~multi-
        # second stall) even though only ~25 rows are ever snippeted.
        _ed_content = (
            "(SELECT content FROM event_documents "
            "WHERE event_document_id = merged.event_document_id)"
        )
        if _match_q:
            ed_snippet = f"ts_headline('english', {_ed_content}, {_match_q}, {_hl_opts})"
        else:
            ed_snippet = f"LEFT({_ed_content}, 200)"

        # Analyzed-meeting snippet — make it clear WHY the meeting surfaced:
        #   1. headline the AI summary; if the term is in it, use that passage;
        #   2. else the match came from a child decision — headline the matching
        #      decision text (headline/statement) looked up by c1_event_id, so the
        #      card quotes the decision that triggered the match;
        #   3. else (no in-text match / plain browse) fall back to the summary opener.
        # Both headlines use the same <mark> convention the frontend already renders.
        # Confined to the OUTER select, so it runs only over the LIMIT/OFFSET window
        # (the decision subquery filters on search_tsv @@ query and matches on the
        # already-projected merged.c1_event_id). Columns are merged-CTE aliases.
        _em_text = "COALESCE(meeting_summary, agenda_summary, body_name, '')"
        if _match_q:
            _summary_hl = f"ts_headline('english', {_em_text}, {_match_q}, {_hl_opts})"
            _decision_hl = (
                "(SELECT ts_headline('english', "
                "string_agg(COALESCE(d.headline, '') || ' ' "
                "|| COALESCE(d.decision_statement, ''), ' '), "
                f"{_match_q}, {_hl_opts}) "
                "FROM event_decision d "
                f"WHERE d.c1_event_id = merged.c1_event_id AND d.search_tsv @@ {_match_q})"
            )
            em_snippet = (
                "CASE "
                f"WHEN {_summary_hl} LIKE '%<mark>%' THEN {_summary_hl} "
                f"WHEN {_decision_hl} LIKE '%<mark>%' THEN {_decision_hl} "
                "ELSE LEFT(COALESCE(meeting_summary, agenda_summary, ''), 200) END"
            )
        else:
            em_snippet = "LEFT(COALESCE(meeting_summary, agenda_summary, ''), 200)"

        # A date sort (#1009) orders every leg by date alone. Relevance (#4634): `rel` first (meeting_relevance_sql),
        # then analyzed meetings, then newest. Without a query every rel is 0, so a browse keeps analyzed-then-newest.
        _dir = date_sort_direction(sort)
        meeting_order_by = meeting_order_sql(_dir)
        em_rel = meeting_relevance_sql(
            "em", q_word_idx, summary=True, decision_match=text_tsquery(q, q_fts_idx) if q_fts_idx else None
        )
        ed_rel = "(CASE WHEN ed.title_hit THEN 3 ELSE 0 END)" if q_word_idx else "0"
        # The transcript pool keeps title matches first, from any date, under Relevance (#4634).
        ed_pool_order = transcript_pool_order_sql(_dir, q_word_idx)
        ed_title_hit = f"(ed.event_title ~* ${q_word_idx})" if q_word_idx else "FALSE"

        dm_leg_sql = (
            f"""
                UNION ALL

                SELECT * FROM (
                    SELECT DISTINCT ON (dm.video_id)
                        FALSE AS is_analyzed,
                        'dm'::text                    AS leg,
                        hashtext(dm.video_id)::bigint AS row_id,
                        NULL::bigint                  AS event_meeting_id,
                        NULL::bigint                  AS event_document_id,
                        dm.meeting_title              AS body_name,
                        dm.jurisdiction_name,
                        NULL                          AS jurisdiction_type,
                        dm.state_code,
                        dm.state,
                        NULL                          AS city,
                        dm.meeting_date::text         AS iso_date,
                        NULL::text                    AS meeting_summary,
                        NULL::text                    AS agenda_summary,
                        dm.video_id,
                        dm.video_url,
                        NULL::varchar                 AS c1_event_id,
                        0                             AS rel
                    FROM data_center_meeting_mention dm
                    WHERE {dm_where_sql}
                    ORDER BY dm.video_id, dm.passage_index
                ) dm_distinct"""
            if dm_where_sql
            else ""
        )

        def events_sql(keyed: bool) -> str:
            # #3271: one row per meeting_key, not per copy. An Open Publica copy of an analysed meeting is left out
            # (the analysed meeting is listed, as the video_id dedup above does); the rest collapse onto their key,
            # the main copy first, so the Open Publica copy shows only when its main copy doesn't match.
            ed_key = meeting_key_sql("ed.video_id", keyed)
            ed_where_k = (
                f"{ed_where_sql} AND {not_copy_of_sql('ed.video_id', 'event_meeting')}" if keyed else ed_where_sql
            )
            return f"""
            WITH merged AS (
                SELECT
                    TRUE  AS is_analyzed,
                    'em'::text                    AS leg,
                    em.event_meeting_id           AS row_id,
                    em.event_meeting_id,
                    NULL::bigint                  AS event_document_id,
                    em.body_name,
                    em.jurisdiction_name,
                    em.jurisdiction_type,
                    em.state_code,
                    em.state,
                    em.city,
                    {em_iso}                      AS iso_date,
                    em.meeting_summary,
                    em.agenda_summary,
                    em.video_id,
                    NULL::text                    AS video_url,
                    em.c1_event_id,
                    {em_rel}                      AS rel
                FROM event_meeting em
                WHERE {em_where_sql}

                UNION ALL

                SELECT * FROM (
                    SELECT DISTINCT ON (ed.meeting_key)
                        FALSE AS is_analyzed,
                        'ed'::text                    AS leg,
                        ed.event_document_id          AS row_id,
                        NULL::bigint                  AS event_meeting_id,
                        ed.event_document_id,
                        ed.event_title                AS body_name,
                        ed.jurisdiction_name,
                        ed.jurisdiction_type,
                        ed.state_code,
                        ed.state,
                        ed.city,
                        ed.event_date::text           AS iso_date,
                        NULL::text                    AS meeting_summary,
                        NULL::text                    AS agenda_summary,
                        ed.video_id,
                        ed.video_url,
                        NULL::varchar                 AS c1_event_id,
                        {ed_rel}                      AS rel
                    FROM (
                        -- Bounded pool of the most-RECENT matching transcripts, so
                        -- DISTINCT ON never sorts the full ~72k-row match set of a
                        -- broad term. content is NOT pulled here (it's detoasted in
                        -- the OUTER select for the LIMIT window only).
                        SELECT
                            ed.event_document_id, ed.event_title, ed.jurisdiction_name,
                            ed.jurisdiction_type, ed.state_code, ed.state, ed.city,
                            ed.event_date, ed.video_id, ed.video_url,
                            {ed_key} AS meeting_key,
                            {ed_title_hit} AS title_hit
                        FROM {ed_rows}
                        WHERE {ed_where_k}
                        ORDER BY {ed_pool_order}
                        LIMIT {meeting_pool_size}
                    ) ed
                    ORDER BY ed.meeting_key, (ed.video_id = ed.meeting_key) DESC, ed.title_hit DESC,
                        ed.event_date DESC NULLS LAST, ed.event_document_id DESC
                ) ed_distinct
                {dm_leg_sql}
            )
            SELECT
                is_analyzed, event_meeting_id, event_document_id,
                body_name, jurisdiction_name, jurisdiction_type,
                state_code, state, city, iso_date,
                video_id, video_url,
                leg,
                CASE
                    WHEN is_analyzed THEN {em_snippet}
                    WHEN leg = 'dm' THEN {_dm_snippet}
                    ELSE {ed_snippet}
                END AS snippet
            FROM merged
            ORDER BY {meeting_order_by}
            LIMIT ${limit_idx} OFFSET ${offset_idx}
        """

        async with pool.acquire() as conn:
            try:
                rows = await conn.fetch(await phrase_on_stored_tsv(conn, events_sql(keyed=True), q), *params)
            except Exception as map_err:  # only the missing map is retried, anything else re-raises
                if not is_missing_meeting_source_map(map_err):
                    raise
                logger.warning("meeting_source_map not published; meetings listed per copy: {}", map_err)
                rows = await conn.fetch(await phrase_on_stored_tsv(conn, events_sql(keyed=False), q), *params)
            body_by_video = await attach_meeting_body_fields(conn, [r['video_id'] for r in rows])

            results = []
            for row in rows:
                body = body_by_video.get(row['video_id'], {})
                location = (
                    f"{row['jurisdiction_name']}, {row['state']}"
                    if row['jurisdiction_name'] and row['state']
                    else (row['jurisdiction_name'] or '')
                )
                # iso_date is already null-guarded in SQL (real ISO date or NULL).
                date_str = row['iso_date'] or ''
                # body_name is the meeting's display name (analyzed: "City Council";
                # unanalyzed: the transcript's event_title). Fall back to the
                # jurisdiction when both are empty.
                title = row['body_name'] or row['jurisdiction_name'] or 'Meeting'

                subtitle = location
                if date_str:
                    subtitle = f"{location} - {date_str}" if location else date_str

                description = row['snippet'] or ''
                # Match the legacy "..." affordance for the truncated-summary case.
                if row['is_analyzed'] and len(description) == 200:
                    description += "..."

                if row['is_analyzed']:
                    results.append(SearchResult(
                        result_type='meeting',
                        title=title,
                        subtitle=subtitle,
                        description=description,
                        url=f"/meetings/{row['event_meeting_id']}",
                        score=1.0,
                        metadata={
                            'jurisdiction': row['jurisdiction_name'],
                            'jurisdiction_type': row['jurisdiction_type'],
                            'state': row['state'],
                            'state_code': row['state_code'],
                            'city': row['city'],
                            'date': date_str,
                            'event_meeting_id': row['event_meeting_id'],
                            'meeting_id': row['event_meeting_id'],
                            'video_id': row['video_id'],
                            'analysis_pending': False,
                            'body_type': body.get('body_type'),
                            'body_type_label': body.get('body_type_label'),
                        }
                    ))
                else:
                    # #4948: always open our in-app meeting detail page (embedded video + source info)
                    # rather than sending readers off-site to YouTube. analysis_pending=True is the
                    # frontend contract for the "Analysis pending" badge.
                    url = _internal_meeting_url(row['video_id'], row['video_url'])
                    results.append(SearchResult(
                        result_type='meeting',
                        title=title,
                        subtitle=subtitle,
                        description=description,
                        url=url,
                        score=0.5,
                        metadata={
                            'jurisdiction': row['jurisdiction_name'],
                            'jurisdiction_type': row['jurisdiction_type'],
                            'state': row['state'],
                            'state_code': row['state_code'],
                            'city': row['city'],
                            'date': date_str,
                            'video_id': row['video_id'],
                            'document_id': row['event_document_id'],
                            'analysis_pending': True,
                            # #1007: found through a verbatim meeting passage, not a transcript row.
                            'source': 'meeting_passage' if row['leg'] == 'dm' else 'transcript',
                            'body_type': body.get('body_type'),
                            'body_type_label': body.get('body_type_label'),
                        }
                    ))

            await open_at_quoted_name(q, results)
            logger.info(f"📅 PostgreSQL events search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL events search error: {e}")
        return []


async def _suggest_corrected_query(conn, raw: str) -> Optional[str]:
    """Map a misspelled document query to its nearest real corpus spelling.

    Splits the raw query into alphabetic terms and, for each term that is NOT
    already a known corpus lexeme (the list holds stems, so "centers" is known
    by "center"; #4179), finds the closest lexeme in
    public.event_document_lexicon by trigram similarity (pg_trgm `%` operator +
    its GIN index, so this is an indexed lookup, not a scan). Returns the
    rebuilt query string only if at least one term was actually corrected,
    otherwise None — so the caller knows whether a fuzzy retry is worthwhile.

    Guards: requires the candidate to share the term's first character (kills
    wild substitutions while still allowing the common transposition/omission
    typos that keep the leading letter, e.g. "flouride" -> "fluoride"). Any
    error (e.g. the lexicon table not yet built) yields None — fuzzy fallback
    is best-effort and never breaks the primary search.

    A name in double quotes is never corrected (#4366): the reader asked for that exact name, so "CareJourney" must say
    "no mentions", not list the meetings that say "Carney". Its known spellings come from ``expand_phrase_spellings``.
    """
    if is_phrase_query(raw):
        return None
    terms = re.findall(r"[a-zA-Z]{3,}", raw or "")
    if not terms:
        return None

    corrected: List[str] = []
    changed = False
    try:
        for term in terms:
            term_l = term.lower()
            row = await conn.fetchrow(
                """
                SELECT word, (word = $1 OR word = ANY(ts_lexize('english_stem', $1))) AS exact
                FROM event_document_lexicon
                WHERE (word % $1 AND left(word, 1) = left($1, 1)) OR word = ANY(ts_lexize('english_stem', $1))
                ORDER BY exact DESC, similarity(word, $1) DESC, document_count DESC
                LIMIT 1
                """,
                term_l,
            )
            if row is None or row["exact"]:
                # Unknown term with no candidate, or already a real word: keep it.
                corrected.append(term)
            else:
                corrected.append(row["word"])
                changed = True
    except Exception as e:  # lexicon missing / pg_trgm absent — skip correction
        logger.warning("Spelling correction is off, the word list can't be read: {}", type(e).__name__)
        return None

    return " ".join(corrected) if changed else None


async def has_stored_transcript_tsv(conn: Any) -> bool:
    """Whether ``event_documents`` carries the stored ``content_tsv`` here (looked up once per process).

    The local warehouse has it; the production copy drops it to save space. Ranking the 400 candidates from it gives
    the same order in 0.3 s as parsing their text does in 11 s (#4140).
    """
    global _stored_transcript_tsv
    if _stored_transcript_tsv is None:
        try:
            _stored_transcript_tsv = bool(
                await conn.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = to_regclass('event_documents') "
                    "AND attname = 'content_tsv' AND NOT attisdropped)"
                )
            )
        except Exception as e:  # noqa: BLE001 - ranking from the text always works
            logger.warning("content_tsv lookup skipped: {}", type(e).__name__)
            return False
    return _stored_transcript_tsv


_PARSED_PHRASE_RE = re.compile(r"to_tsvector\('english', (b\.)?content\) @@ websearch_to_tsquery")


async def phrase_on_stored_tsv(conn: Any, sql: str, query: str | None) -> str:
    """``sql`` with a quoted name looked up in the stored ``content_tsv``, where every transcript has it (#4366).

    An index knows which transcripts hold the words, not that they are side by side, so Postgres checks each one. On
    ``to_tsvector('english', content)`` that parses the whole transcript again: "delta dental" took 61 s and every quoted
    search timed out. ``content_tsv`` is the same vector, already parsed. Words without quotes need no check, so their SQL
    is unchanged, and so is a database without the column.
    """
    global _stored_transcript_tsv_filled
    if not is_phrase_query(query) or not await has_stored_transcript_tsv(conn):
        return sql
    if _stored_transcript_tsv_filled is None:
        try:
            _stored_transcript_tsv_filled = not await conn.fetchval(
                "SELECT EXISTS (SELECT 1 FROM event_documents WHERE content_tsv IS NULL AND content IS NOT NULL)"
            )
        except Exception as e:  # noqa: BLE001 - matching on the text always works
            logger.warning("content_tsv check skipped: {}", type(e).__name__)
            return sql
    if not _stored_transcript_tsv_filled:
        return sql
    return _PARSED_PHRASE_RE.sub(lambda m: f"{m.group(1) or ''}content_tsv @@ websearch_to_tsquery", sql)


def phrase_start_seconds(segments: Any, phrases: Sequence[str]) -> Optional[int]:
    """The second a name is first said in timed captions (``[{"text", "start"}, ...]``), or None (#4366).

    A name can run over two captions, so the captions are joined and the match is traced back to the one it starts in.
    Words match whole and in order, with a plural or possessive ending allowed as the search itself allows it.
    """
    if isinstance(segments, str):
        segments = json.loads(segments)
    text, offsets, starts = "", [], []
    for seg in segments or []:
        if not isinstance(seg, dict) or seg.get("start") is None or not seg.get("text"):
            continue
        offsets.append(len(text))
        starts.append(float(seg["start"]))
        text += f"{seg['text']} "
    found = []
    for phrase in phrases:
        words = re.findall(r"\w+", phrase)
        if words:
            m = re.search(r"\b" + r"\W+".join(map(re.escape, words)) + r"(?:'?s)?\b", text, re.IGNORECASE)
            if m:
                found.append(m.start())
    return int(starts[bisect_right(offsets, min(found)) - 1]) if found else None


async def open_at_quoted_name(query: str | None, results: List[SearchResult]) -> None:
    """Make each result for a quoted name open where the name is said (#4366): ``?t=`` and ``metadata.start_seconds``.

    Only transcripts with times can answer (YouTube captions, most Granicus ones). The others open at the start, as before.
    Best-effort: a database without ``segments`` changes nothing.
    """
    phrases = re.findall(r'"([^"]+)"', expand_phrase_spellings(query or ""))
    by_video = {r.metadata.get("video_id"): r for r in results if r.metadata.get("video_id") and r.url.startswith("/meetings/")}
    if not phrases or not by_video:
        return
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT video_id, segments FROM event_documents WHERE video_id = ANY($1::text[]) AND segments IS NOT NULL",
                list(by_video),
            )
        for row in rows:
            start = phrase_start_seconds(row["segments"], phrases)
            result = by_video[row["video_id"]]
            if start and "start_seconds" not in result.metadata:
                result.metadata["start_seconds"] = start
                result.url = f"{result.url}?t={start}"
    except Exception as e:  # noqa: BLE001 - the result still opens, at the start
        logger.warning("quoted name start times skipped: {}", type(e).__name__)


async def suggest_corrected_query(raw: str | None) -> str | None:
    """The nearest real spelling of a whole search query, or None (#4141).

    Wraps `_suggest_corrected_query` with its own pooled connection, under the same transaction-scoped
    `enable_seqscan = off` the documents leg uses, so unified search can correct a no-match query for every type.
    Best-effort: any error (no pool, no lexicon) yields None and the search answers as typed.
    """
    if not raw or not raw.strip():
        return None
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute("SET LOCAL enable_seqscan = off")
            return await _suggest_corrected_query(conn, raw)
    except Exception as e:  # noqa: BLE001 — best-effort; the search answers as typed
        logger.debug(f"search query correction skipped: {e}")
        return None


DC_PASSAGE_RESULT_CAP = 3


async def search_data_center_meeting_passages_pg(
    conn,
    query: str,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = DC_PASSAGE_RESULT_CAP,
) -> List[SearchResult]:
    """Passages from the recordings of company-hosted data center meetings (#552).

    Reads public.data_center_community_event_passage: ~3-minute windows of a confirmed event's own
    recording (never a news channel's coverage), with the matching words in <mark>. Each result links
    to the video at the window's first second and says the host is a company, not a government.
    Returns [] when the table is not published yet.
    """
    where = [f"to_tsvector('english', passage_text) @@ {text_tsquery(query, 1)}"]
    params: list = [expand_phrase_spellings(query)]
    if state:
        params.append(state.upper())
        where.append(f"state_code = ${len(params)}")
    if city and city.strip():
        params.append(city.strip())
        where.append(f"lower(city) = lower(${len(params)})")
    params.append(max(1, limit))
    sql = f"""
        SELECT community_event_passage_id, community_event_id, video_id, watch_url, start_seconds,
               event_title, event_date, host_name, project_name, city, state_code, state,
               ts_headline('english', passage_text, {text_tsquery(query, 1)},
                           'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>') AS snippet
        FROM data_center_community_event_passage
        WHERE {" AND ".join(where)}
        ORDER BY ts_rank(to_tsvector('english', passage_text), {text_tsquery(query, 1)}) DESC,
                 event_date DESC NULLS LAST, community_event_passage_id
        LIMIT ${len(params)}
    """
    try:
        rows = await conn.fetch(sql, *params)
    except asyncpg.exceptions.UndefinedTableError:
        return []
    results: List[SearchResult] = []
    for row in rows:
        date_str = row['event_date'].strftime('%Y-%m-%d') if row['event_date'] else ''
        place = ", ".join(p for p in (row['city'], row['state']) if p)
        host = f"Hosted by {row['host_name']}" if row['host_name'] else "Hosted by a company"
        results.append(SearchResult(
            result_type='document',
            title=row['event_title'] or 'Company-hosted community meeting',
            subtitle=" - ".join(p for p in (host + " (company meeting, not a government meeting)", place, date_str) if p),
            description=row['snippet'] or '',
            url=row['watch_url'],
            score=1.0,
            metadata={
                'document_id': row['community_event_passage_id'],
                'document_type': 'transcript',
                'document_source': 'data_center_community_event',
                'community_event_id': row['community_event_id'],
                'video_id': row['video_id'],
                'video_url': row['watch_url'],
                'start_seconds': float(row['start_seconds']) if row['start_seconds'] is not None else None,
                'host_name': row['host_name'],
                'project_name': row['project_name'],
                'state': row['state'],
                'state_code': row['state_code'],
                'city': row['city'],
                'date': date_str,
            },
        ))
    return results



async def search_documents_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    county_fips: Optional[str] = None,
    sort: Optional[str] = None,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """
    Full-text search over event documents (meeting transcripts) using PostgreSQL.

    Searches the body text of public.event_documents (transcripts today) and
    returns a highlighted snippet of the matching passage so results show *why*
    they matched, plus the linkable meeting it belongs to.

    Args:
        query: Search text (matched against the document body)
        state: Filter by state code ('MA') or full name ('Massachusetts')
        city: Filter by city name (matched against jurisdiction_name / city)
        limit: Max results

    Returns:
        List of SearchResult objects
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_clauses = []
        params = []
        param_idx = 1

        if state:
            where_clauses.append(f"state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # City scope — exact, case-insensitive match on jurisdiction_name OR city
        # (mirrors search_events_pg / search_bills_pg), so a city browse doesn't
        # leak the rest of the state's transcripts. jurisdiction_name is the
        # reliably-populated column; city is the OR fallback.
        # county_fips SUPERSEDES city: widen to the county's city/town name set
        # (single lower-cased text[] param). Unresolvable county -> FALSE.
        if county_fips and county_fips.strip():
            _county_names = await resolve_county_city_names(county_fips)
            if _county_names:
                where_clauses.append(
                    f"(lower(jurisdiction_name) = ANY(${param_idx}) "
                    f"OR lower(city) = ANY(${param_idx}))"
                )
                params.append([n.lower() for n in _county_names])
                param_idx += 1
            else:
                where_clauses.append("FALSE")
        elif city and city.strip():
            where_clauses.append(
                f"(lower(jurisdiction_name) = lower(${param_idx}) OR lower(city) = lower(${param_idx}))"
            )
            params.append(city.strip())
            param_idx += 1

        where_clauses.extend(date_range_where(text_day("event_date", bool(query and query.strip())), dates, params))
        param_idx = len(params) + 1

        # Full-text body search over the transcript body. The serving copy drops
        # the materialized content_tsv column, so the MATCH is on the EXPRESSION
        # to_tsvector('english', content), backed by the expression GIN index
        # event_documents_content_fts_idx (so matching is still index-only — no
        # per-row detoast in the WHERE). RANK re-tokenizes content, but only over
        # the bounded candidate pool below (a few hundred rows), not the full
        # match set. ts_headline reads raw `content` for the LIMIT window only.
        if query and query.strip():
            where_clauses.append(
                f"to_tsvector('english', content) @@ {text_tsquery(query, param_idx)}"
            )
            params.append(expand_phrase_spellings(query))
            q_idx = param_idx
            param_idx += 1

            order_by = (
                f"{phrase_boost_order_sql('__RANK_TSV__', query, q_idx)}"
                f"ts_rank(__RANK_TSV__, "
                f"{text_tsquery(query, q_idx)}) DESC, event_date DESC NULLS LAST"
            )
            # Highlighted snippet around the matching passage
            snippet_sql = (
                f"ts_headline('english', content, {text_tsquery(query, q_idx)}, "
                f"'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>')"
            )
        else:
            order_by = "event_date DESC NULLS LAST"
            snippet_sql = "LEFT(content, 200)"

        # A date sort (#1009) replaces the relevance order; the candidate pool follows the same direction so
        # "oldest first" reaches the oldest matches, not the oldest of the most recent ones.
        _tx_dir = date_sort_direction(sort) or 'DESC'
        if date_sort_direction(sort):
            order_by = f"event_date {_tx_dir} NULLS LAST"

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        capped_limit = min(limit, DOCUMENT_RESULT_CAP)
        safe_offset = max(offset, 0)

        # Columns every result row needs, shared by both query shapes below.
        select_cols = (
            "event_document_id, event_id, document_type, document_source, "
            "video_id, event_title, event_date, jurisdiction_name, "
            "jurisdiction_type, state_code, state, city, video_url, word_count"
        )

        if query and query.strip():
            # Two-phase: a GIN-indexed pool of the most RECENT matches (cheap —
            # the index alone, no per-row detoast), then ts_rank + ts_headline
            # only that bounded pool. Avoids ranking/detoasting ~64k rows for a
            # common term. Pool covers the requested page.
            pool_size = max(DOCUMENT_CANDIDATE_POOL, safe_offset + capped_limit)
            sql = f"""
                WITH candidates AS (
                    SELECT {select_cols}, content__STORED_TSV__
                    FROM event_documents
                    WHERE __WHERE__
                    ORDER BY event_date {_tx_dir} NULLS LAST, event_document_id {_tx_dir}
                    LIMIT {pool_size}
                )
                SELECT {select_cols}, {snippet_sql} AS snippet
                FROM candidates
                ORDER BY {order_by}, event_document_id DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
            """
        else:
            # No text query → just the most recent transcripts (optionally scoped
            # to a place). Sort and LIMIT BEFORE reading `content` so Postgres
            # only detoasts the returned page instead of every matching row
            # (~6.8k rows in a state -> >12s timeout without the 2-step CTE; #2124).
            sql = f"""
                WITH top_docs AS (
                    SELECT {select_cols}
                    FROM event_documents
                    WHERE __WHERE__
                    ORDER BY {order_by}, event_document_id DESC
                    LIMIT ${param_idx} OFFSET ${param_idx + 1}
                )
                SELECT t.*, LEFT(d.content, 200) AS snippet
                FROM top_docs t
                JOIN event_documents d USING (event_document_id)
                ORDER BY t.{order_by}, t.event_document_id DESC
            """
        # Bound the snippet/detoast work regardless of the caller's over-fetch.
        params.append(capped_limit)
        params.append(safe_offset)

        # #3271: one meeting, one result. An Open Publica copy whose meeting's main copy has a transcript here is
        # left out (the main copy's transcript is listed). Without meeting_source_map, every copy is listed.
        keyed_sql = sql.replace(
            "__WHERE__", f"{where_sql} AND {not_copy_of_sql('event_documents.video_id', 'event_documents')}"
        )
        plain_sql = sql.replace("__WHERE__", where_sql)

        async with pool.acquire() as conn:
            stored_tsv = bool(query and query.strip()) and await has_stored_transcript_tsv(conn)
            keyed_sql, plain_sql = (
                s.replace("__STORED_TSV__", ", content_tsv" if stored_tsv else "").replace(
                    "__RANK_TSV__",
                    "coalesce(content_tsv, to_tsvector('english', content))"
                    if stored_tsv
                    else "to_tsvector('english', content)",
                )
                for s in (keyed_sql, plain_sql)
            )

            keyed_sql = await phrase_on_stored_tsv(conn, keyed_sql, query)
            plain_sql = await phrase_on_stored_tsv(conn, plain_sql, query)

            # The planner under-costs the content detoast and prefers a seq
            # scan over the GIN index; for the bounded candidate pool the index
            # is ~60x faster, so force it for this single-table query only
            # (transaction-scoped via SET LOCAL — never leaks to the pooled
            # connection). Both the initial fetch AND the fuzzy retry run inside,
            # so the corrected-spelling pass stays fast too.
            async def fetch_page(page_sql: str):
                async with conn.transaction():
                    if query and query.strip():
                        await conn.execute("SET LOCAL enable_seqscan = off")
                    return await conn.fetch(page_sql, *params)

            sql = keyed_sql
            try:
                rows = await fetch_page(sql)
            except Exception as map_err:  # only the missing map is retried
                if not is_missing_meeting_source_map(map_err):
                    raise
                logger.warning("meeting_source_map not published; transcripts listed per copy: {}", map_err)
                sql = plain_sql
                rows = await fetch_page(sql)

            # Fuzzy fallback: a correctly-formed full-text query that matches
            # nothing is almost always a misspelling ("flouride"). Map each
            # term to its nearest real corpus spelling and retry once so the
            # user gets the meetings they meant instead of an empty page.
            # First page only, and only when there is a text query (q_idx set).
            # Runs under the same SET LOCAL enable_seqscan = off as the page.
            corrected_query: Optional[str] = None
            if query and query.strip() and not rows and offset == 0:
                async with conn.transaction():
                    await conn.execute("SET LOCAL enable_seqscan = off")
                    suggestion = await _suggest_corrected_query(conn, query)
                if suggestion and suggestion.lower() != query.strip().lower():
                    params[q_idx - 1] = suggestion
                    rows = await fetch_page(sql)
                    if rows:
                        corrected_query = suggestion
                    logger.info(
                        f"📄 documents fuzzy fallback: {query!r} -> "
                        f"{suggestion!r} ({len(rows)} rows)"
                    )

            results = []
            for row in rows:
                location = f"{row['jurisdiction_name']}, {row['state']}" if row['jurisdiction_name'] and row['state'] else ''
                date_str = row['event_date'].strftime('%Y-%m-%d') if row['event_date'] else ''
                title = row['event_title'] or 'Meeting transcript'
                subtitle = f"{location} - {date_str}".strip(' -')

                # #4948 / #4211: open our in-app meeting detail page (video, summary, transcript, source info)
                # for every transcript passage, including orphan rows with event_id IS NULL.
                url = _internal_meeting_url(row['video_id'], row['video_url'])

                results.append(SearchResult(
                    result_type='document',
                    title=title,
                    subtitle=subtitle,
                    description=row['snippet'] or '',
                    url=url,
                    score=1.0,
                    metadata={
                        'document_id': row['event_document_id'],
                        'document_type': row['document_type'],
                        'document_source': row['document_source'],
                        'meeting_id': row['event_id'],
                        'video_id': row['video_id'],
                        'jurisdiction': row['jurisdiction_name'],
                        'jurisdiction_type': row['jurisdiction_type'],
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'city': row['city'],
                        'date': date_str,
                        'video_url': row['video_url'],
                        'word_count': row['word_count'],
                        # Present only when the original query matched nothing and
                        # we transparently searched a corrected spelling instead.
                        # Lets the UI show a "showing results for X" affordance.
                        'corrected_from': query if corrected_query else None,
                        'corrected_query': corrected_query,
                    }
                ))

            await open_at_quoted_name(query, results)

            # #552: a few passages from company-hosted meeting recordings, on the first page of a text search.
            if query and query.strip() and offset == 0 and not (county_fips and county_fips.strip()):
                try:
                    results.extend(await search_data_center_meeting_passages_pg(conn, query, state, city))
                except Exception as dc_err:  # never let the extra leg break document search
                    logger.warning("data center meeting passages skipped: {}", dc_err)

            logger.info(f"📄 PostgreSQL documents search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL documents search error: {e}")
        return []


def _jurisdiction_display_name(jurisdiction_id: Optional[str]) -> str:
    """Derive a human display name from a jurisdiction_id slug.

    event_meeting_document has no city/jurisdiction_name column, so we synthesize
    one from the slug (e.g. 'tuscaloosa_0177256' -> 'Tuscaloosa'): drop the trailing
    '_<census-geoid>' segment, then title-case the remaining slug words.
    """
    if not jurisdiction_id:
        return ''
    slug = re.sub(r'_[^_]*$', '', jurisdiction_id)
    return slug.replace('_', ' ').replace('-', ' ').strip().title()


async def search_meeting_documents_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    document_type: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    sort: Optional[str] = None,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """Full-text search over official meeting documents (agenda / minutes /
    attachments) backed by public.event_meeting_document.

    Mirrors search_documents_pg: the newest MEETING_DOC_CANDIDATE_POOL matches are picked from the index first, then
    ranked on their opening text, then the page is highlighted (#4140). Matching covers the served text plus
    title/body; ensure_search_indexes indexes that expression. The total still counts every match
    (search.count_meeting_documents). The mart has no city/jurisdiction_name column, so the display name
    and the optional city filter are derived from the jurisdiction_id slug.

    Args:
        query: Search text (matched against the served text, title and body)
        state: Filter by state code ('AL') or full name ('Alabama')
        city: Filter by city name (matched against the jurisdiction_id slug)
        document_type: One of 'agenda' | 'minutes' | 'attachment' (whitelisted)
        limit: Max results
        offset: Pagination offset

    Returns:
        List of SearchResult objects (result_type='meeting_document')
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_clauses: List[str] = []
        params: List[Any] = []
        param_idx = 1

        if state:
            where_clauses.append(f"state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # Whitelist the document_type filter to the known mart values; silently
        # ignore anything else so a stray value can't 500 or filter to nothing.
        if document_type and document_type.strip().lower() in {'agenda', 'minutes', 'attachment'}:
            where_clauses.append(f"document_type = ${param_idx}")
            params.append(document_type.strip().lower())
            param_idx += 1

        # City scope — best-effort. The mart has no city column, so normalize the
        # jurisdiction_id slug (drop trailing census-geoid segment, collapse
        # non-alphanumerics to spaces) and compare to the requested city.
        if city and city.strip():
            where_clauses.append(
                "regexp_replace(lower(regexp_replace(jurisdiction_id, '_[^_]*$', '')), "
                f"'[^a-z0-9]+', ' ', 'g') = lower(${param_idx})"
            )
            params.append(city.strip())
            param_idx += 1

        where_clauses.extend(date_range_where(text_day("doc_date", bool(query and query.strip())), dates, params))
        param_idx = len(params) + 1

        if query and query.strip():
            where_clauses.append(
                f"{_MEETING_DOC_TSV} @@ {text_tsquery(query, param_idx)}"
            )
            params.append(expand_phrase_spellings(query))
            q_idx = param_idx
            param_idx += 1

            order_by = (
                f"{phrase_boost_order_sql(_MEETING_DOC_RANK_TSV, query, q_idx)}"
                f"ts_rank({_MEETING_DOC_RANK_TSV}, {text_tsquery(query, q_idx)}) DESC, "
                "doc_date DESC NULLS LAST"
            )
            _opening = f"left(coalesce(content, meeting_title, ''), {MEETING_DOC_SNIPPET_CHARS})"
            _tsq = text_tsquery(query, q_idx)
            _hl = "'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>'"
            # Some documents run to 3 million characters: highlight the opening when the match is in it.
            snippet_sql = (
                f"CASE WHEN to_tsvector('english', {_opening}) @@ {_tsq} "
                f"THEN ts_headline('english', {_opening}, {_tsq}, {_hl}) "
                f"ELSE ts_headline('english', coalesce(content, meeting_title, ''), {_tsq}, {_hl}) END"
            )
        else:
            order_by = "doc_date DESC NULLS LAST, event_meeting_document_id"
            snippet_sql = "LEFT(coalesce(content, meeting_title, ''), 200)"

        # A date sort (#1009) replaces the relevance order; the snippet still marks the match.
        _doc_dir = date_sort_direction(sort)
        if _doc_dir:
            order_by = f"doc_date {_doc_dir} NULLS LAST, event_meeting_document_id"

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"
        capped_limit = min(limit, DOCUMENT_RESULT_CAP)
        safe_offset = max(offset, 0)

        select_cols = (
            "event_meeting_document_id, event_meeting_id, jurisdiction_id, "
            "document_type, document_url, doc_date, body_name, meeting_title, "
            "state_code, state, word_count"
        )

        if query and query.strip():
            # Ids first: sorting every match with its text would read every match's text.
            pool_size = max(MEETING_DOC_CANDIDATE_POOL, safe_offset + capped_limit)
            sql = f"""
                WITH pool AS MATERIALIZED (
                    SELECT event_meeting_document_id
                    FROM event_meeting_document
                    WHERE {where_sql}
                    ORDER BY doc_date {_doc_dir or 'DESC'} NULLS LAST, event_meeting_document_id
                    LIMIT {pool_size}
                ),
                candidates AS MATERIALIZED (
                    SELECT {select_cols}, content
                    FROM pool JOIN event_meeting_document USING (event_meeting_document_id)
                ),
                page AS MATERIALIZED (
                    SELECT *, row_number() OVER (ORDER BY {order_by}, event_meeting_document_id) AS page_rank
                    FROM candidates
                    ORDER BY page_rank
                    LIMIT ${param_idx} OFFSET ${param_idx + 1}
                )
                SELECT {select_cols}, {snippet_sql} AS snippet FROM page ORDER BY page_rank
            """
        else:
            sql = f"""
                SELECT {select_cols}, {snippet_sql} AS snippet
                FROM event_meeting_document
                WHERE {where_sql}
                ORDER BY {order_by}
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
            """
        params.append(capped_limit)
        params.append(safe_offset)

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

        results: List[SearchResult] = []
        for row in rows:
            jurisdiction = _jurisdiction_display_name(row['jurisdiction_id'])
            date_str = row['doc_date'].strftime('%Y-%m-%d') if row['doc_date'] else ''
            doc_type = row['document_type'] or ''
            title = row['meeting_title'] or (
                f"{doc_type.title()} document" if doc_type else 'Meeting document'
            )
            subtitle = f"{jurisdiction}, {row['state']} - {date_str}".strip(' -')

            results.append(SearchResult(
                result_type='meeting_document',
                title=title,
                subtitle=subtitle,
                description=row['snippet'] or '',
                url=row['document_url'],
                score=1.0,
                metadata={
                    'document_id': row['event_meeting_document_id'],
                    'document_type': row['document_type'],
                    'body_name': row['body_name'],
                    'date': date_str,
                    'jurisdiction': jurisdiction,
                    'state': row['state'],
                    'state_code': row['state_code'],
                    'meeting_id': row['event_meeting_id'],
                    'document_url': row['document_url'],
                    'word_count': row['word_count'],
                }
            ))

        logger.info(f"📄 PostgreSQL meeting-documents search: {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"PostgreSQL meeting-documents search error: {e}")
        return []


async def search_bills_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    session: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """
    Search legislation referenced in meetings, backed by the public.event_bill mart
    (AI-extracted bill / ordinance references from meeting analysis).

    Replaces the retired `bills_search` table. event_bill is a thinner,
    meeting-derived feed: it carries no abstract / legislative session / action
    history, so the `session` filter is accepted for back-compat but NOT applied
    (there is no session column to filter on).

    Args:
        query: Search text (matched against bill title + official number)
        state: Filter by state code (e.g., 'MA') or full name (e.g., 'Massachusetts')
        session: Accepted for back-compat; event_bill has no session column (ignored)
        limit: Max results

    Returns:
        List of SearchResult objects (result_type='bill')
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        # Build WHERE clauses
        where_clauses = []
        params = []
        param_idx = 1

        if state:
            where_clauses.append(f"state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # Location scope. event_bill is local legislation (ordinances/resolutions);
        # jurisdiction_name is always populated, city only sometimes. A city browse
        # (e.g. "Tuscaloosa") must not leak the rest of the state's bills, so match
        # the requested city against either column.
        if city and city.strip():
            where_clauses.append(
                f"(lower(jurisdiction_name) = lower(${param_idx}) OR lower(city) = lower(${param_idx}))"
            )
            params.append(city.strip())
            param_idx += 1

        where_clauses.extend(decision_date_exists(dates, params, "event_bill.c1_event_id"))
        param_idx = len(params) + 1

        # Text search across title + official number (the only text event_bill carries)
        if query and query.strip():
            _bill_q_idx = param_idx
            where_clauses.append(f"""(
                to_tsvector('english', COALESCE(title, '')) @@ {text_tsquery(query, _bill_q_idx)}
                OR LOWER(official_number) LIKE LOWER(${param_idx + 1})
            )""")
            params.append(query)
            params.append(like_pattern(query))
            param_idx += 2

            _bill_tsv = "to_tsvector('english', COALESCE(title, ''))"
            order_by = (
                f"{phrase_boost_order_sql(_bill_tsv, query, _bill_q_idx)}"
                f"ts_rank({_bill_tsv}, "
                f"{text_tsquery(query, _bill_q_idx)}) DESC, extracted_at DESC"
            )
        else:
            order_by = "extracted_at DESC"

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        sql = f"""
            SELECT
                event_bill_id,
                official_number,
                title,
                leg_type,
                status,
                relevance,
                jurisdiction_name,
                jurisdiction_type,
                state_code,
                state,
                city,
                c1_event_id,
                analysis_id,
                extracted_at,
                (SELECT m.body_name FROM event_meeting m WHERE m.c1_event_id = event_bill.c1_event_id LIMIT 1) AS body_name
            FROM event_bill
            WHERE {where_sql}
            ORDER BY {order_by}, event_bill_id DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(max(offset, 0))

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            # "Rezoning at <address>" is meeting text: filtered as on its own page (#5551), before it is cut to fit.
            from api.privacy_redaction import LEGISLATION_FIELDS, redact_response

            results = []
            for row in await redact_response([dict(r) for r in rows], LEGISLATION_FIELDS):
                # Format title
                bill_title = row['title'] or 'Untitled legislation'
                number = row['official_number']
                title = f"{number}: {bill_title}" if number else bill_title
                if len(title) > 120:
                    title = title[:117] + "..."

                # Subtitle: location + status
                location = (
                    f"{row['jurisdiction_name']}, {row['state']}"
                    if row['jurisdiction_name'] and row['state']
                    else (row['state'] or '')
                )
                subtitle = " • ".join(p for p in (location, row['status']) if p)

                # Description: the AI relevance note, else the title itself
                description = row['relevance'] or bill_title
                if description and len(description) > 200:
                    description = description[:200] + "..."

                results.append(SearchResult(
                    result_type='bill',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    url=f"/bills/{row['event_bill_id']}",
                    score=1.0,
                    metadata={
                        'event_bill_id': row['event_bill_id'],
                        'official_number': row['official_number'],
                        'leg_type': row['leg_type'],
                        'status': row['status'],
                        'relevance': row['relevance'],
                        'jurisdiction': row['jurisdiction_name'],
                        'jurisdiction_type': row['jurisdiction_type'],
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'city': row['city'],
                        'meeting_id': row['analysis_id'],
                        'c1_event_id': row['c1_event_id'],
                        'extracted_at': row['extracted_at'].isoformat() if row['extracted_at'] else None,
                    }
                ))

            # Also surface REAL legislation from the OpenStates bills serving
            # relation (`bills`; title GIN-indexed by bills_title_fts_idx).
            # event_bill above is only the meeting-derived ordinance feed, so a
            # policy term ("fluoride") never reached actual statehouse bills.
            # Unqualified `bills` resolves via the connection search_path to the
            # serving layer published by publish_public_serving: a full view over
            # gold.bills in dev (search_path=public; or gold.bills directly on the
            # private gold instance), and a Neon-scoped TABLE (recent sessions,
            # lean columns + its own FTS index) on the Neon-served prod. Wrapped in
            # try/except so it degrades to nothing where `bills` isn't published.
            # Only runs on a text query: a no-query browse of 1.55M bills belongs
            # on the dedicated /bills page, not the unified search.
            if query and query.strip():
                try:
                    q = query.strip()
                    # Title FTS ONLY — served by the bills_title_fts_idx GIN index
                    # (sub-ms over 1.55M rows). Do NOT OR-in an `identifier ILIKE
                    # '%q%'`: a leading-wildcard ILIKE is un-indexable, and OR-ing it
                    # with the GIN match forces a full 1.55M-row seq scan (~11s ->
                    # trips SUBSEARCH_TIMEOUT_S and degrades bills to empty). Bill
                    # numbers don't contain policy words, so there's nothing to lose.
                    leg_params = [q]
                    leg_state = ""
                    if state:
                        leg_params.append(state.upper())
                        leg_state = " AND state_code = $2"
                    leg_state += "".join(
                        f" AND {c}" for c in date_range_where("latest_action_date", dates, leg_params)
                    )
                    leg_params.append(limit)
                    leg_sql = f"""
                        SELECT identifier, title, session_name, state_code, year
                        FROM bills
                        WHERE to_tsvector('english', coalesce(title, '')) @@ plainto_tsquery('english', $1){leg_state}
                        ORDER BY ts_rank(to_tsvector('english', coalesce(title, '')),
                                         plainto_tsquery('english', $1)) DESC,
                                 year DESC NULLS LAST
                        LIMIT ${len(leg_params)}
                    """
                    for lr in await conn.fetch(leg_sql, *leg_params):
                        ident = lr['identifier'] or ''
                        ltitle = lr['title'] or 'Untitled bill'
                        disp = f"{ident}: {ltitle}" if ident else ltitle
                        if len(disp) > 120:
                            disp = disp[:117] + "..."
                        sc = lr['state_code']
                        # Detail route /bill/{state}-{identifier} (BillDetail page ->
                        # /api/bills/{state}-{number}); only linkable with both parts.
                        url = f"/bill/{sc.lower()}-{ident}" if (sc and ident) else ""
                        # year -> string at the JSON/wire boundary (never a number).
                        year_str = str(lr['year']) if lr['year'] is not None else None
                        subtitle = " • ".join(
                            b for b in (sc, lr['session_name'], year_str) if b
                        )
                        results.append(SearchResult(
                            result_type='bill',
                            title=disp,
                            subtitle=subtitle,
                            description=ltitle,
                            url=url,
                            # Just below the meeting-derived event_bill (1.0) so the
                            # locally-relevant ordinance references lead the tab.
                            score=0.95,
                            metadata={
                                'identifier': ident,
                                'state_code': sc,
                                'session_name': lr['session_name'],
                                'year': year_str,
                                'source': 'legislation',
                            }
                        ))
                except Exception as leg_err:
                    # `bills` serving relation not yet published, or any error:
                    # degrade to just the event_bill results.
                    logger.debug(f"Legislative bills search skipped: {leg_err}")

            logger.info(f"📜 PostgreSQL bills search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL bills search error: {e}")
        return []


# A topic's decision, when we hold it: the two share an id, and the meeting must match too (#4282). Expects the topic
# row as ``t``.
TOPIC_HAS_DECISION_SQL = (
    "EXISTS (SELECT 1 FROM event_decision d"
    " WHERE d.event_decision_id = t.event_topic_id AND d.analysis_id = t.analysis_id)"
)


def passage_around(text: str, query: Optional[str], length: int = 200) -> str:
    """A long text cut to ``length`` characters round the first word typed, so the reader sees why it matched (#5568)."""
    if len(text) <= length:
        return text
    words = [w for w in re.findall(r"[^\W_]+", (query or "").lower()) if w not in _NAME_STOP_WORDS]
    found = re.search(r"\b(?:" + "|".join(map(re.escape, words)) + ")", text, re.IGNORECASE) if words else None
    if not found or found.end() <= length - 3:
        return text[:length - 3] + "..."
    start = text.rfind(" ", 0, max(1, found.start() - length // 3)) + 1
    end = start + length - 6
    return "..." + text[start:end] + ("..." if end < len(text) else "")


def topic_page_url(event_topic_id: str, event_meeting_id: Optional[int], has_decision: bool) -> Optional[str]:
    """The page a meeting topic opens: its decision, else its meeting. A topic has no page of its own (#4282)."""
    if has_decision:
        return f"/decisions/{event_topic_id}"
    return f"/meetings/{event_meeting_id}" if event_meeting_id is not None else None


def own_topic_results(query: Optional[str], topic_tsquery: Optional[str] = None) -> List[SearchResult]:
    """The site's own topics matching the words (#5568). None under an advanced topic filter, which already names one."""
    if topic_tsquery:
        return []
    return [
        SearchResult(
            result_type='topic',
            title=t.name,
            subtitle='Topic we follow',
            description=t.evidence,
            url=f"/stories/{quote(t.slug, safe='')}",
            score=float(WHOLE_NAME_SCORE),
            metadata={'topic_slug': t.slug},
        )
        for t in matching_topics(query)
    ]


async def search_topics_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    ntee_code: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    topic_tsquery: Optional[str] = None,
) -> List[SearchResult]:
    """
    Search meeting topics, backed by the public.event_topic mart (AI-extracted
    discussion themes from meeting analysis).

    Replaces the retired `bronze.bronze_topics` table. event_topic is thinner: it
    carries a primary_theme + headline but no NTEE classification, so the
    `ntee_code` filter is accepted for back-compat but NOT applied. Unlike the old
    bronze feed it DOES carry state, so the `state` filter now works.

    Args:
        query: Search query (matched against headline + primary_theme)
        state: Filter by state code (e.g., 'MA') or full name (e.g., 'Massachusetts')
        ntee_code: Accepted for back-compat; event_topic has no NTEE column (ignored)
        limit: Max results to return

    The site's own topics that match the words come first (#5568, ``api.search_topics``): each opens its topic page and
    can be followed. ``count_topics`` counts the same ones.

    Returns:
        List of SearchResult objects (result_type='topic')
    """
    own = own_topic_results(query, topic_tsquery)
    results: List[SearchResult] = own[max(offset, 0):max(offset, 0) + limit]
    offset, limit = max(0, max(offset, 0) - len(own)), limit - len(results)
    if limit <= 0:
        return results

    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_conditions = []
        params = []
        param_idx = 1

        if state:
            where_conditions.append(f"state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # Location scope. event_topic carries jurisdiction_name (always set) and a
        # sparser city column; a city browse must not leak the rest of the state's
        # topics, so match the city against either (mirrors bills/decisions).
        if city and city.strip():
            where_conditions.append(
                f"(lower(jurisdiction_name) = lower(${param_idx}) OR lower(city) = lower(${param_idx}))"
            )
            params.append(city.strip())
            param_idx += 1

        if query and query.strip():
            where_conditions.append(f"""(
                to_tsvector('english', COALESCE(headline, '') || ' ' || COALESCE(primary_theme, ''))
                @@ plainto_tsquery('english', ${param_idx})
                OR primary_theme ILIKE ${param_idx + 1}
            )""")
            params.append(query)
            params.append(f"%{query}%")
            param_idx += 2

            order_by = (
                f"ts_rank(to_tsvector('english', COALESCE(headline, '') || ' ' || COALESCE(primary_theme, '')), "
                f"plainto_tsquery('english', ${param_idx - 2})) DESC, extracted_at DESC"
            )
        else:
            order_by = "extracted_at DESC"

        if topic_tsquery:
            # Civic-topic filter (Advanced): narrow extracted themes to those whose
            # headline/theme text matches the chosen named topic's keyword set
            # (OR-tsquery built by the caller from public.civicsearch_topic).
            where_conditions.append(
                f"to_tsvector('english', COALESCE(headline, '') || ' ' || COALESCE(primary_theme, '')) "
                f"@@ to_tsquery('english', ${param_idx})"
            )
            params.append(topic_tsquery)
            param_idx += 1

        where_sql = " AND ".join(where_conditions) if where_conditions else "TRUE"

        sql = f"""
            WITH page AS MATERIALIZED (
            SELECT
                event_topic_id,
                analysis_id,
                decision_id,
                primary_theme,
                headline,
                jurisdiction_name,
                jurisdiction_type,
                state_code,
                state,
                city,
                c1_event_id,
                extracted_at
            FROM event_topic
            WHERE {where_sql}
            ORDER BY {order_by}, event_topic_id DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
            )
            SELECT t.*, {TOPIC_HAS_DECISION_SQL} AS has_decision
            FROM page t
            ORDER BY {order_by}, event_topic_id DESC
        """
        params.append(limit)
        params.append(max(offset, 0))

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            for row in rows:
                # event_topic has no standalone topic field; the theme names it
                title = row['primary_theme'] or 'Untitled Topic'
                if len(title) > 100:
                    title = title[:100] + "..."

                # Subtitle: location
                location = (
                    f"{row['jurisdiction_name']}, {row['state']}"
                    if row['jurisdiction_name'] and row['state']
                    else (row['state'] or '')
                )
                subtitle = location

                # Description is the headline
                description = row['headline'] or ''
                if description and len(description) > 200:
                    description = description[:200] + "..."

                results.append(SearchResult(
                    result_type='topic',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    url=topic_page_url(row['event_topic_id'], row['analysis_id'], row['has_decision']),
                    score=1.0,
                    metadata={
                        'id': row['event_topic_id'],
                        'decision_id': row['decision_id'],
                        'meeting_id': row['analysis_id'],
                        'primary_theme': row['primary_theme'],
                        'jurisdiction': row['jurisdiction_name'],
                        'jurisdiction_type': row['jurisdiction_type'],
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'city': row['city'],
                        'c1_event_id': row['c1_event_id'],
                        'extracted_at': row['extracted_at'].isoformat() if row['extracted_at'] else None
                    }
                ))

            logger.info(f"📋 PostgreSQL topics search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL topics search error: {e}")
        return []


async def search_decisions_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    outcome: Optional[str] = None,
    city: Optional[str] = None,
    sort: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    question_id: Optional[str] = None,
    topic_tsquery: Optional[str] = None,
    county_fips: Optional[str] = None,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """
    Search governance decisions, backed by the public.event_decision mart
    (AI-extracted policy decisions from meeting analysis).

    Replaces the retired `bronze.bronze_decisions` table. event_decision has no
    standalone `topic` / `decision_method` / `decision_date` columns (those lived
    in the old bronze feed); it does carry state, so the `state` filter now works.

    Args:
        query: Search query (matched against headline, decision_statement, primary_theme)
        state: Filter by state code (e.g., 'MA') or full name (e.g., 'Massachusetts')
        outcome: Filter by outcome (APPROVED, DENIED, DEFERRED, etc.)
        limit: Max results to return

    Returns:
        List of SearchResult objects (result_type='decision')
    """
    # Normalize state input to 2-letter code
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_conditions = []
        params = []
        param_idx = 1

        if state:
            where_conditions.append(f"d.state_code = ${param_idx}")
            params.append(state.upper())
            param_idx += 1

        # Location scope. event_decision carries jurisdiction_name (always set) and
        # a sparser city column; a city browse (e.g. "Tuscaloosa") must not leak
        # decisions from the rest of the state, so match the city against either.
        # county_fips SUPERSEDES city: widen to the SET of city/town names in the
        # county (resolved via the crosswalk) as a single lower-cased text[] param.
        # An unresolvable county matches NOTHING (FALSE) — never widens to the state.
        if county_fips and county_fips.strip():
            _county_names = await resolve_county_city_names(county_fips)
            if _county_names:
                where_conditions.append(
                    f"(lower(d.jurisdiction_name) = ANY(${param_idx}) "
                    f"OR lower(d.city) = ANY(${param_idx}))"
                )
                params.append([n.lower() for n in _county_names])
                param_idx += 1
            else:
                where_conditions.append("FALSE")
        elif city and city.strip():
            where_conditions.append(
                f"(lower(d.jurisdiction_name) = lower(${param_idx}) OR lower(d.city) = lower(${param_idx}))"
            )
            params.append(city.strip())
            param_idx += 1

        where_conditions.extend(decision_date_exists(dates, params, "d.c1_event_id"))
        param_idx = len(params) + 1

        has_query = bool(query and query.strip())
        rank_idx = None
        if has_query:
            # d.search_tsv is the persisted, GIN-indexed tsvector over
            # headline || decision_statement || primary_theme (built in the
            # event_decision mart) — same expression the column was generated
            # from, so this is a drop-in for the old ad-hoc to_tsvector and uses
            # the index instead of recomputing per row.
            where_conditions.append(f"(d.search_tsv @@ {text_tsquery(query, param_idx)})")
            params.append(query.strip())
            rank_idx = param_idx
            param_idx += 1

        if outcome:
            # event_decision stores title-case outcomes ('Approved'); match
            # case-insensitively so callers can pass any casing.
            where_conditions.append(f"LOWER(d.outcome) = LOWER(${param_idx})")
            params.append(outcome)
            param_idx += 1

        if question_id:
            # Policy-question filter (Advanced): keep only decisions that
            # instantiate the chosen cross-jurisdiction question. public.question_instance
            # bridges a local_decision's event_decision_id to a policy_question.
            where_conditions.append(
                f"EXISTS (SELECT 1 FROM question_instance qi "
                f"WHERE qi.source_type = 'local_decision' "
                f"AND qi.source_id = d.event_decision_id "
                f"AND qi.question_id = ${param_idx})"
            )
            params.append(question_id)
            param_idx += 1

        topic_idx = None
        if topic_tsquery:
            # Civic-topic filter (Advanced): narrow to decisions whose searchable
            # text matches the chosen named topic's keyword set. topic_tsquery is an
            # OR-tsquery ('kw1 | kw2 | ...') built by the caller from the served
            # public.civicsearch_topic catalog; search_tsv is the GIN-indexed vector.
            where_conditions.append(f"d.search_tsv @@ to_tsquery('english', ${param_idx})")
            params.append(topic_tsquery)
            topic_idx = param_idx
            param_idx += 1

        where_sql = " AND ".join(where_conditions) if where_conditions else "TRUE"

        # Meeting date (full ISO text) + body name come from event_meeting joined on
        # c1_event_id; event_date is often blank, so fall back to meeting_date. Some
        # rows carry the literal 'unknown' instead of a date — only accept a real
        # ISO YYYY-MM-DD so it sorts correctly and never renders "(unknown)".
        meeting_date_expr = (
            "CASE WHEN COALESCE(NULLIF(m.event_date, ''), NULLIF(m.meeting_date, '')) "
            "~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' "
            "THEN COALESCE(NULLIF(m.event_date, ''), NULLIF(m.meeting_date, '')) END"
        )

        # Sort modes — the pager shows 20 per page; let users reorder them.
        s = (sort or 'relevance').lower()
        if s in ('date_asc', 'oldest'):
            order_by = f"{meeting_date_expr} ASC NULLS LAST, d.extracted_at ASC"
        elif s in ('date_desc', 'newest', 'date'):
            order_by = f"{meeting_date_expr} DESC NULLS LAST, d.extracted_at DESC"
        elif s == 'theme':
            order_by = "d.primary_theme ASC NULLS LAST, d.extracted_at DESC"
        elif s == 'outcome':
            order_by = "d.outcome ASC NULLS LAST, d.extracted_at DESC"
        elif has_query:
            # relevance (default when there's a text query): exact phrase matches first
            order_by = (
                f"{phrase_boost_order_sql('d.search_tsv', query, rank_idx)}"
                f"ts_rank(d.search_tsv, "
                f"{text_tsquery(query, rank_idx)}) DESC, {meeting_date_expr} DESC NULLS LAST"
            )
        else:
            # relevance with no query -> newest meeting first
            order_by = f"{meeting_date_expr} DESC NULLS LAST, d.extracted_at DESC"

        # Match-evidence snippet: whenever a text query OR a topic filter is
        # active, surface the passage of the decision (headline + statement) that
        # actually matched, with the matched terms wrapped in <mark>…</mark> — so
        # the tile shows the user WHY it was associated with their search/filter,
        # not just the decision title. In plain browse mode (no filter) there is
        # nothing to highlight, so we emit NULL and fall back to the leading text
        # of the statement below. ts_headline only detoasts the result window.
        decision_text_expr = "concat_ws('. ', NULLIF(d.headline, ''), NULLIF(d.decision_statement, ''))"
        headline_opts = "'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>'"
        if has_query:
            snippet_expr = (
                f"ts_headline('english', {decision_text_expr}, "
                f"{text_tsquery(query, rank_idx)}, {headline_opts})"
            )
        elif topic_idx is not None:
            snippet_expr = (
                f"ts_headline('english', {decision_text_expr}, "
                f"to_tsquery('english', ${topic_idx}), {headline_opts})"
            )
        else:
            snippet_expr = "NULL"

        sql = f"""
            SELECT
                d.event_decision_id,
                d.analysis_id,
                d.decision_id,
                d.subject_id,
                d.headline,
                d.decision_statement,
                d.outcome,
                d.primary_theme,
                d.vote_tally,
                d.jurisdiction_name,
                d.jurisdiction_type,
                d.state_code,
                d.state,
                d.city,
                d.c1_event_id,
                d.extracted_at,
                {snippet_expr} AS snippet,
                m.body_name AS meeting_name,
                {meeting_date_expr} AS meeting_date,
                m.video_id AS meeting_video_id,
                ii.competing_views_count AS competing_views_count,
                ii.votes_yes AS ii_votes_yes,
                ii.votes_no AS ii_votes_no,
                (SELECT ds.speaker_ids FROM public.decision_speakers ds
                 WHERE ds.event_decision_id = d.event_decision_id) AS speaker_ids
            FROM event_decision d
            LEFT JOIN event_meeting m ON m.c1_event_id = d.c1_event_id
            LEFT JOIN item_interestingness ii ON ii.event_decision_id = d.event_decision_id
            WHERE {where_sql}
            ORDER BY {order_by}, d.event_decision_id DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(max(offset, 0))

        from api.decision_voices import shorten_ref
        from api.routes.decision_people import is_school_board

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                # Title is the headline (the actual decision)
                title = row['headline'] or row['decision_statement'] or 'Untitled Decision'
                if len(title) > 150:
                    title = title[:150] + "..."

                # Subtitle includes theme + outcome + location
                subtitle_parts = []
                if row['primary_theme']:
                    subtitle_parts.append(row['primary_theme'])
                if row['outcome']:
                    subtitle_parts.append(row['outcome'])
                location = (
                    f"{row['jurisdiction_name']}, {row['state']}"
                    if row['jurisdiction_name'] and row['state']
                    else (row['state'] or '')
                )
                if location:
                    subtitle_parts.append(location)
                # Meeting + date so each row shows where/when the decision happened.
                meeting_date = row['meeting_date']
                meeting_name = row['meeting_name']
                meeting_bits = " ".join(
                    p for p in (
                        meeting_name,
                        f"({meeting_date})" if meeting_date else None,
                    ) if p
                )
                if meeting_bits:
                    subtitle_parts.append(meeting_bits)
                subtitle = " • ".join(subtitle_parts)

                # Description is the match-evidence snippet (ts_headline with
                # <mark> highlights) when a query/topic filter is active, so the
                # tile shows WHY this decision matched; otherwise the leading text
                # of the decision_statement for context. Only truncate the plain
                # fallback — a highlighted snippet is already short and clipping it
                # could sever a <mark>…</mark> pair.
                snippet = row['snippet']
                description = snippet or row['decision_statement'] or row['headline'] or ''
                if description and '<mark>' not in description and len(description) > 200:
                    description = description[:200] + "..."

                speaker_ids = _raw_speaker_slugs(row['speaker_ids'])
                school = is_school_board(
                    row['jurisdiction_name'], row['meeting_name'], row['headline'], jurisdiction_type=row['jurisdiction_type']
                )
                results.append(SearchResult(
                    result_type='decision',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    url=f"/decisions/{row['event_decision_id']}",
                    score=1.0,
                    metadata={
                        'id': row['event_decision_id'],
                        'decision_id': row['decision_id'],
                        # Written from what the item is about, so it can hold a resident's name (#5610).
                        'subject_id': shorten_ref(
                            row['subject_id'], speaker_ids, row['jurisdiction_name'], school_board=school
                        ),
                        'meeting_id': row['analysis_id'],
                        'meeting_name': meeting_name,
                        'meeting_date': meeting_date,
                        'meeting_video_id': row['meeting_video_id'],
                        # Canonical thumbnail key the frontend reads
                        # (result.metadata.video_id); from the meeting recording
                        # joined on c1_event_id. None when there's no recording.
                        'video_id': row['meeting_video_id'],
                        'outcome': row['outcome'],
                        'primary_theme': row['primary_theme'],
                        'vote_tally': row['vote_tally'],
                        # Contestedness signals from public.item_interestingness
                        # (LEFT JOIN — None when the decision has no scored row).
                        'competing_views_count': row['competing_views_count'],
                        'votes_yes': row['ii_votes_yes'],
                        'votes_no': row['ii_votes_no'],
                        # person_id slugs of named testimony (public.decision_speakers,
                        # jsonb -> text via asyncpg). [] when the decision has none;
                        # the frontend humanizes the slugs via parseSpeaker().
                        'speakers': _parse_speaker_slugs(speaker_ids, school_board=school),
                        'jurisdiction': row['jurisdiction_name'],
                        'jurisdiction_type': row['jurisdiction_type'],
                        'state': row['state'],
                        'state_code': row['state_code'],
                        'city': row['city'],
                        'c1_event_id': row['c1_event_id'],
                        'extracted_at': row['extracted_at'].isoformat() if row['extracted_at'] else None
                    }
                ))

            logger.info(f"⚖️ PostgreSQL decisions search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL decisions search error: {e}")
        return []


async def search_questions_pg(
    query: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    question_id: Optional[str] = None,
) -> List[SearchResult]:
    """
    Search the cross-jurisdiction policy-question registry, backed by the
    public.policy_question mart (canonical questions clustered from decisions and
    bills, e.g. "Should the city fluoridate its water?").

    Query mode matches canonical_text with a case-insensitive ILIKE (the registry
    is small — curated/clustered questions — so a trigram-style ILIKE mirrors the
    lighter sibling types like causes/topics without needing an FTS index). Browse
    mode (no query) surfaces the curated featured questions first
    (is_featured desc, display_order asc nulls last), then the rest by reach.

    Args:
        query: Search text (matched against canonical_text)
        limit: Max results
        offset: Pagination offset

    Returns:
        List of SearchResult objects (result_type='question')
    """
    try:
        pool = await get_db_pool()

        where_conditions: List[str] = []
        params: List[Any] = []
        param_idx = 1

        # For now the whole site focuses on the curated/pinned "big questions"
        # only, so search (browse AND query mode) is scoped to the featured set.
        # Drop this predicate to search the full clustered registry again.
        where_conditions.append("is_featured = true")

        has_query = bool(query and query.strip())
        if has_query:
            # Match the neutral canonical_text OR any registered alias (brand/
            # colloquial terms not in the canonical phrasing, e.g. 'airbnb'/'vrbo'
            # for the short-term-rental question). EXISTS over unnest(aliases) so a
            # substring query still hits a single alias element.
            where_conditions.append(
                f"(canonical_text ILIKE ${param_idx} "
                f"OR EXISTS (SELECT 1 FROM unnest(aliases) a WHERE a ILIKE ${param_idx}))"
            )
            params.append(f"%{query.strip()}%")
            param_idx += 1
            # Shorter (more specific) canonical_text first, then by reach.
            order_by = "length(canonical_text) ASC, instances_total DESC NULLS LAST"
        else:
            # Browse: curated featured rows first, in editorial order, then reach.
            order_by = (
                "is_featured DESC, display_order ASC NULLS LAST, "
                "instances_total DESC NULLS LAST"
            )

        if question_id:
            # Question filter (Advanced): pin the registry to the single chosen
            # question so the Questions tab mirrors the decisions filtered alongside it.
            where_conditions.append(f"question_id = ${param_idx}")
            params.append(question_id)
            param_idx += 1

        where_sql = " AND ".join(where_conditions) if where_conditions else "TRUE"

        sql = f"""
            SELECT
                question_id,
                canonical_text,
                topic_code,
                primary_theme,
                scope,
                status,
                instances_total,
                jurisdictions_total,
                jurisdictions_approved,
                is_featured,
                display_order
            FROM policy_question
            WHERE {where_sql}
            ORDER BY {order_by}, question_id ASC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(max(offset, 0))

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                title = row['canonical_text'] or 'Untitled Question'
                if len(title) > 200:
                    title = title[:200] + "..."

                # Humanize the coarse theme bucket for the subtitle (same
                # replace/title convention the jurisdictions type uses).
                theme = row['primary_theme']
                theme_label = theme.replace('_', ' ').title() if theme else ''

                # Comparative-reach hint when the rollup is populated.
                reach_bits = []
                if row['jurisdictions_total']:
                    reach_bits.append(f"{row['jurisdictions_total']} jurisdictions")
                if row['instances_total']:
                    reach_bits.append(f"{row['instances_total']} instances")
                reach = " • ".join(reach_bits)

                subtitle = " • ".join(p for p in (theme_label, reach) if p)
                description = theme_label

                results.append(SearchResult(
                    result_type='question',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    url=f"/policy-question/{row['question_id']}",
                    score=1.0,
                    metadata={
                        'id': row['question_id'],
                        'question_id': row['question_id'],
                        'topic_code': row['topic_code'],
                        'primary_theme': row['primary_theme'],
                        'scope': row['scope'],
                        'status': row['status'],
                        'instances_total': row['instances_total'],
                        'jurisdictions_total': row['jurisdictions_total'],
                        'jurisdictions_approved': row['jurisdictions_approved'],
                        'is_featured': row['is_featured'],
                        'display_order': row['display_order'],
                    }
                ))

            logger.info(f"❓ PostgreSQL questions search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL questions search error: {e}")
        return []


async def search_causes_pg(
    query: Optional[str] = None,
    limit: int = 10,
    offset: int = 0
) -> List[SearchResult]:
    """
    Search causes / NTEE categories, backed by the public.tag mart
    (vocabulary='ntee' — the hierarchical NTEE taxonomy).

    Replaces the retired `data/gold/reference/causes_ntee_codes.parquet` feed.
    Supports browse mode (no query): returns the most popular / lowest codes first.

    Args:
        query: Search text (matched against the NTEE label, description, and code)
        limit: Max results

    Returns:
        List of SearchResult objects (result_type='cause')
    """
    try:
        pool = await get_db_pool()

        where_clauses = ["vocabulary = 'ntee'"]
        params = []
        param_idx = 1

        if query and query.strip():
            where_clauses.append(f"""(
                to_tsvector('english', COALESCE(label, '') || ' ' || COALESCE(description, ''))
                @@ plainto_tsquery('english', ${param_idx})
                OR source_code ILIKE ${param_idx + 1}
            )""")
            params.append(query)
            params.append(f"%{query}%")
            param_idx += 2

            order_by = (
                f"ts_rank(to_tsvector('english', COALESCE(label, '') || ' ' || COALESCE(description, '')), "
                f"plainto_tsquery('english', ${param_idx - 2})) DESC, source_code ASC"
            )
        else:
            # Browse mode: popularity first, then code order
            order_by = "COALESCE(popularity_rank, 2147483647) ASC, source_code ASC"

        where_sql = " AND ".join(where_clauses)

        sql = f"""
            SELECT
                tag_id,
                source_code,
                label,
                description,
                breadcrumb,
                category,
                subcategory,
                depth
            FROM tag
            WHERE {where_sql}
            ORDER BY {order_by}
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(max(offset, 0))

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                code = row['source_code']
                title = row['label'] or code or 'NTEE Category'
                # Prefer the hierarchy breadcrumb as context, else the description
                description = row['breadcrumb'] or row['description'] or row['category'] or ''

                results.append(SearchResult(
                    result_type='cause',
                    title=title,
                    subtitle=f"NTEE Code: {code}" if code else 'NTEE Category',
                    description=description,
                    url=f"/nonprofits?ntee_code={code}",
                    score=1.0,
                    metadata={
                        'tag_id': row['tag_id'],
                        'ntee_code': code,
                        'ntee_type': 'ntee',
                        'category': row['category'],
                        'subcategory': row['subcategory'],
                        'breadcrumb': row['breadcrumb'],
                        'depth': row['depth'],
                    }
                ))

            logger.info(f"🎯 PostgreSQL causes search: {len(results)} results")
            return results

    except Exception as e:
        logger.error(f"PostgreSQL causes search error: {e}")
        return []


async def search_grants_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
) -> List[SearchResult]:
    """
    Search nonprofit grants, backed by the public.grant mart (GivingTuesday 990
    Schedule I Part II grant lines: grantor org -> grantee, cash amount, purpose).

    public.grant has no FTS / tsvector column, so the query is matched with ILIKE
    against grantor_name, grantee_name, and purpose.

    Location is filtered by the GRANTOR's geography:
      - jurisdiction_id -> grantor_master_org_id is bridged to that jurisdiction
        (mdm_bridge_org_jurisdiction), the same exact-scope path as org search.
      - else state -> direct grantor_state_code match (indexed, ~100% populated).
      - else/also city -> direct lower(grantor_city_norm) match (indexed alongside
        grantor_state_code). Direct is fine for v1 given the coverage.

    Results are ordered by amount DESC (biggest grants first), so a bare browse
    (no query) returns the largest grants.

    Args:
        query: Search text (matched against grantor_name, grantee_name, purpose)
        state: Filter by grantor state code ('MA') or full name ('Massachusetts')
        city: Filter by grantor city (direct grantor_city_norm match)
        jurisdiction_id: Exact grantor jurisdiction scope via the org bridge
        limit: Max results
        offset: Pagination offset

    Returns:
        List of SearchResult objects (result_type='grant')
    """
    # Normalize state input to 2-letter code (matches grantor_state_code)
    state = normalize_state_input(state)

    try:
        pool = await get_db_pool()

        where_clauses = []
        params = []
        param_idx = 1

        # Grantor-location scope. jurisdiction_id (exact) goes through the org
        # bridge; otherwise fall back to the indexed direct grantor columns.
        if jurisdiction_id:
            where_clauses.append(
                f"grantor_master_org_id IN ("
                f"SELECT master_org_id FROM mdm_bridge_org_jurisdiction "
                f"WHERE jurisdiction_id = ${param_idx})"
            )
            params.append(jurisdiction_id)
            param_idx += 1
        else:
            if state:
                where_clauses.append(f"grantor_state_code = ${param_idx}")
                params.append(state.upper())
                param_idx += 1
            if city:
                where_clauses.append(f"lower(grantor_city_norm) = lower(${param_idx})")
                params.append(city.strip())
                param_idx += 1

        # No tsvector column on public.grant — ILIKE prefilter + whole-word ~*
        # match (#4634) so "oral health" never returns "Behavioral Health" grants.
        has_query = bool(query and query.strip())
        if has_query:
            q = query.strip()
            where_clauses.append(f"""(
                (grantor_name ILIKE ${param_idx} AND grantor_name ~* ${param_idx + 1})
                OR (grantee_name ILIKE ${param_idx} AND grantee_name ~* ${param_idx + 1})
                OR (purpose ILIKE ${param_idx} AND purpose ~* ${param_idx + 1})
            )""")
            params.append(like_pattern(q))
            params.append(word_pattern(q))
            param_idx += 2

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        # When scoped to a state/city without a text query, fence the location
        # filter so Postgres uses the grantor_state_code index instead of
        # scanning the global 6.7M-row amount DESC index (~8s -> ~2s; #2124).
        if not has_query and not jurisdiction_id and (state or city):
            sql = f"""
                WITH scoped AS MATERIALIZED (
                    SELECT
                        grant_id,
                        grantor_name,
                        grantor_state_code,
                        grantor_city_norm,
                        grantee_name,
                        grantee_city,
                        grantee_state_code,
                        amount,
                        purpose,
                        tax_year,
                        source_url
                    FROM "grant"
                    WHERE {where_sql}
                )
                SELECT *
                FROM scoped
                ORDER BY amount DESC NULLS LAST
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
            """
        else:
            sql = f"""
                SELECT
                    grant_id,
                    grantor_name,
                    grantor_state_code,
                    grantor_city_norm,
                    grantee_name,
                    grantee_city,
                    grantee_state_code,
                    amount,
                    purpose,
                    tax_year,
                    source_url
                FROM "grant"
                WHERE {where_sql}
                ORDER BY amount DESC NULLS LAST
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
            """
        params.append(limit)
        params.append(offset)

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                grantor = row['grantor_name'] or 'Unknown grantor'
                grantee = row['grantee_name'] or 'Unknown grantee'
                title = f"{grantor} → {grantee}"

                amount = row['amount']
                amount_str = f"${amount:,}" if amount is not None else None

                # Grantor location for context: title-case the (lowercased)
                # city and expand the 2-letter code to the full state name
                # ("boston", "MA" -> "Boston, Massachusetts"). Raw codes stay in
                # metadata below; this only affects the human-facing subtitle.
                _city = (row['grantor_city_norm'] or '').strip()
                _city_display = _city.title() if _city else ''
                _code = row['grantor_state_code'] or ''
                _state_display = _STATE_CODE_TO_NAME.get(_code, _code)
                grantor_location = ", ".join(
                    p for p in (_city_display, _state_display) if p
                )

                subtitle = " • ".join(
                    p for p in (amount_str, grantor_location) if p
                )

                # Description: amount + purpose (the part that matched, if long).
                purpose = passage_around(row['purpose'] or '', query)
                description = " • ".join(
                    p for p in (amount_str, purpose) if p
                ) or 'Nonprofit grant'

                results.append(SearchResult(
                    result_type='grant',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    url=f"/grants/{row['grant_id']}",
                    score=1.0,
                    metadata={
                        'grant_id': row['grant_id'],
                        'grantor_name': grantor,
                        'grantee_name': grantee,
                        'amount': amount,
                        'purpose': row['purpose'],
                        'tax_year': str(row['tax_year']) if row['tax_year'] is not None else None,
                        # Naming contract: grantor location is the card's geography.
                        'state': row['grantor_state_code'],
                        'state_code': row['grantor_state_code'],
                        'city': row['grantor_city_norm'],
                        'grantee_city': row['grantee_city'],
                        'grantee_state_code': row['grantee_state_code'],
                        'source_url': row['source_url'],
                    }
                ))

            logger.info(f"💰 PostgreSQL grants search: {len(results)} results")
            return results

    except asyncpg.exceptions.UndefinedTableError as e:
        # The grant mart may be unbuilt in some envs — degrade gracefully instead
        # of 500-ing the whole unified search.
        logger.warning(f"public.grant not found, skipping grants search: {e}")
        return []
    except Exception as e:
        logger.error(f"PostgreSQL grants search error: {e}")
        return []


async def search_grant_opportunities_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
) -> List[SearchResult]:
    """
    Search federal grant OPPORTUNITIES, backed by the public.grant_opportunity
    mart (Grants.gov Search2 — prospective funding open / forecasted for
    application).

    DISTINCT from search_grants_pg: that searches the 990 Schedule I `grant` mart
    ("who got funded"); this searches open opportunities ("what's available now")
    and returns result_type='grant_opportunity'.

    public.grant_opportunity has no FTS / tsvector column, so the query is matched
    with ILIKE against title, agency_name, and opportunity_number.

    Location: opportunities carry no resolved org/jurisdiction geography yet, so
    `state` / `city` / `jurisdiction_id` are accepted for signature parity with
    the other search functions but do not filter results (federal opportunities
    are national). When geography enrichment lands, scope here.

    Ordering: still-open opportunities first (is_open DESC), then soonest
    application deadline (close_date ASC), so a bare browse surfaces the most
    actionable opportunities.

    Returns:
        List of SearchResult objects (result_type='grant_opportunity'). The url is the
        canonical public Grants.gov detail page (external_url).
    """
    try:
        pool = await get_db_pool()

        where_clauses = []
        params: list = []
        param_idx = 1

        has_query = bool(query and query.strip())
        if has_query:
            q = query.strip()
            where_clauses.append(f"""(
                title ILIKE ${param_idx}
                OR agency_name ILIKE ${param_idx}
                OR opportunity_number ILIKE ${param_idx}
            )""")
            params.append(f"%{q}%")
            param_idx += 1

        where_sql = " AND ".join(where_clauses) if where_clauses else "TRUE"

        sql = f"""
            SELECT
                opportunity_id,
                opportunity_number,
                title,
                agency_code,
                agency_name,
                open_date,
                close_date,
                opp_status,
                aln,
                is_open,
                external_url
            FROM grant_opportunity
            WHERE {where_sql}
            ORDER BY is_open DESC, close_date ASC NULLS LAST
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.append(limit)
        params.append(offset)

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

            results = []
            for row in rows:
                title = row['title'] or row['opportunity_number'] or 'Grant opportunity'

                agency = row['agency_name'] or row['agency_code'] or ''
                # close_date is a real date -> ISO string at the JSON boundary.
                close_date = row['close_date']
                close_str = close_date.isoformat() if close_date else None
                status = (row['opp_status'] or '').capitalize()

                subtitle = " • ".join(
                    p for p in (agency, status) if p
                )

                if close_str:
                    deadline = (
                        f"Closes {close_str}" if row['is_open']
                        else f"Closed {close_str}"
                    )
                else:
                    deadline = "No close date"
                description = " • ".join(
                    p for p in (row['opportunity_number'], deadline) if p
                ) or 'Federal grant opportunity'

                results.append(SearchResult(
                    result_type='grant_opportunity',
                    title=title,
                    subtitle=subtitle,
                    description=description,
                    # External Grants.gov detail page (no internal detail route).
                    url=row['external_url'] or '',
                    score=1.0,
                    metadata={
                        'opportunity_id': row['opportunity_id'],
                        'opportunity_number': row['opportunity_number'],
                        'agency_code': row['agency_code'],
                        'agency_name': row['agency_name'],
                        'open_date': row['open_date'].isoformat() if row['open_date'] else None,
                        'close_date': close_str,
                        'opp_status': row['opp_status'],
                        'aln': row['aln'],
                        'is_open': row['is_open'],
                        'external_url': row['external_url'],
                    }
                ))

            logger.info(f"🏛️ PostgreSQL grant opportunities search: {len(results)} results")
            return results

    except asyncpg.exceptions.UndefinedTableError as e:
        # The grant_opportunity mart may be unbuilt in some envs — degrade
        # gracefully instead of 500-ing the whole unified search.
        logger.warning(f"public.grant_opportunity not found, skipping grant opportunities search: {e}")
        return []
    except Exception as e:
        logger.error(f"PostgreSQL grant opportunities search error: {e}")
        return []


# ---------------------------------------------------------------------------
# News stories (#1941)
# ---------------------------------------------------------------------------

NEWS_CANDIDATE_CAP = 300


async def news_matches(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    dates: Optional[DateRange] = None,
) -> List[dict]:
    """News stories in scope that pass the serving-time name gate, best match first.

    Reads ONLY ``public.news_story`` (rows already passed the dbt ``news_gate``); ``news_item`` and bronze are never
    touched. The title is matched with ``to_tsvector('english', title) @@ plainto_tsquery`` and ``ts_headline``
    (``<mark>`` tags) is the match evidence, returned as ``snippet``. State filters on ``state_code``; city joins
    ``jurisdictions`` on ``jurisdiction_id`` and matches the place name like ``/api/news`` does. ``county_fips`` is not
    applied: news is held at state and place grain only. The serving-time name gate (``/api/news`` gate 3) then drops
    any headline with a private name, and duplicate headlines keep the first.
    """
    from core_lib.text import normalize_place_name, place_name_sql

    from api.privacy_redaction import ensure_officials
    from api.routes.news import apply_gates, ensure_place_names

    state = normalize_state_input(state)
    params: list = []

    def _p(value: Any) -> str:
        params.append(value)
        return f"${len(params)}"

    has_query = bool(query and query.strip())
    where: List[str] = []
    if state:
        where.append(f"s.state_code = {_p(state.upper())}")
    if city and city.strip():
        where.append(f"(j.name IS NOT NULL AND {place_name_sql('j.name', _p(normalize_place_name(city.strip())) + '::text')})")
    # The day as the result shows it (UTC).
    where.extend(date_range_where("(s.story_at AT TIME ZONE 'UTC')::date", dates, params))
    if has_query:
        qi = _p(query.strip())
        where.append(f"to_tsvector('english', s.title) @@ plainto_tsquery('english', {qi}::text)")
        snippet = (
            f"ts_headline('english', s.title, plainto_tsquery('english', {qi}::text), "
            "'MaxFragments=1, MinWords=3, MaxWords=40, StartSel=<mark>, StopSel=</mark>')"
        )
        order = f"ts_rank(to_tsvector('english', s.title), plainto_tsquery('english', {qi}::text)) DESC, s.story_at DESC NULLS LAST"
    else:
        snippet = "s.title"
        order = "s.story_at DESC NULLS LAST"
    cap = _p(NEWS_CANDIDATE_CAP)
    sql = f"""
        SELECT s.news_story_id, s.news_item_id, s.topic_slug, s.title, s.url, s.url_kind, s.publisher, s.story_at,
               s.state_code, s.jurisdiction_id, j.name AS jurisdiction_name, {snippet} AS snippet
        FROM news_story s
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id
        WHERE {" AND ".join(where) if where else "TRUE"}
        ORDER BY {order}, s.news_story_id
        LIMIT {cap}::int
    """
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
            # City and town names for the name gate's place exception, loaded as /api/news does (#3258).
            await ensure_place_names(conn, [state, *(r["state_code"] for r in rows)])
        await ensure_officials()
    except asyncpg.exceptions.UndefinedTableError as e:
        logger.warning(f"public.news_story not found, skipping news search: {e}")
        return []
    kept, _withheld = apply_gates(rows)
    # apply_gates copies the row dict, so the snippet and ids ride along.
    return kept


async def search_news_pg(
    query: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    dates: Optional[DateRange] = None,
) -> List[SearchResult]:
    """News stories as search results (``result_type='news'``). See ``news_matches`` for scope and gates.

    ``description`` is the headline with the matched words in ``<mark>`` (verbatim: it is the title itself); with no
    text query it is the plain headline. ``url`` is the publisher's link (external).
    """
    try:
        rows = await news_matches(query, state, city, dates)
    except Exception as e:
        logger.error(f"PostgreSQL news search error: {e}")
        return []
    results: List[SearchResult] = []
    for r in rows[max(offset, 0): max(offset, 0) + limit]:
        story_at = r.get("story_at")
        date_str = story_at.strftime('%Y-%m-%d') if story_at else None
        publisher = r.get("publisher") or ''
        place = r.get("jurisdiction_name") or r.get("state_code") or ''
        story_id = r.get('news_story_id')
        results.append(SearchResult(
            result_type='news',
            title=re.sub(r"</?mark>", "", r["title"] or "", flags=re.IGNORECASE),
            # #3199: a pasted story's link is a search for its headline, never presented as the article.
            subtitle=" • ".join(
                p for p in (publisher, date_str, place, "link searches for the headline" if r.get("url_kind") == "search" else None) if p
            ),
            description=r.get("snippet") or r["title"] or '',
            # #5045: open our intermediary news page (source, archive.org when held, summary, citations).
            url=f"/news/{quote(str(story_id), safe='')}" if story_id else r["url"],
            score=1.0,
            metadata={
                'news_story_id': story_id,
                'source_url': r["url"],
                'source': publisher or None,
                'date': date_str,
                'state_code': r.get('state_code'),
                'jurisdiction': r.get('jurisdiction_name'),
                'jurisdiction_id': r.get('jurisdiction_id'),
                'topic_slug': r.get('topic_slug'),
                'url_kind': r.get('url_kind') or 'article',
            },
        ))
    logger.info(f"PostgreSQL news search: {len(results)} results")
    return results


NEWSLETTER_CANDIDATE_CAP = 300
# The text the GIN index on weekly_edition_item covers (#4415). Keep it byte for byte the same as the index in
# weekly_edition_item.sql, or Postgres reads every line instead.
NEWSLETTER_LINE_TSV = "to_tsvector('english', coalesce(i.title, '') || ' ' || coalesce(i.summary, ''))"


def newsletter_matches_sql(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    dates: DateRange | None = None,
    count_only: bool = False,
    cap: int = NEWSLETTER_CANDIDATE_CAP,
) -> tuple[str, list[Any]]:
    """The SQL and its values for past Our Town Weekly editions in scope (#4415), best match first.

    With words: one row per (place, week) whose own lines match, from ``public.weekly_edition_item`` through its text
    index. A line counts only in the edition of the place it comes from (``from_jurisdiction_id = jurisdiction_id``), so
    a city's line isn't found twice, once more in its county's roll-up. The best line comes back as its title and summary,
    with what the privacy filter needs to read them (``newsletter_snippets``): the body and place it is about and, for a
    decision, its sentence. With no words: the newest editions in scope that had a meeting. ``state`` and ``city``
    scope through ``jurisdictions``; ``dates`` keep ``week_start``. ``count_only`` gives one row, ``n``: every edition
    in scope, with no cap. ``cap`` is how many editions the list returns, best first.
    """
    from core_lib.text import normalize_place_name, place_name_sql

    state = normalize_state_input(state)
    params: list[Any] = []

    def _p(value: Any) -> str:
        params.append(value)
        return f"${len(params)}"

    has_query = bool(query and query.strip())
    scope: list[str] = []
    if state:
        scope.append(f"j.state_code = {_p(state.upper())}")
    if city and city.strip():
        scope.append(f"{place_name_sql('j.name', _p(normalize_place_name(city.strip())) + '::text')}")
    if has_query:
        qi = _p(query.strip())
        tsq = f"plainto_tsquery('english', {qi}::text)"
        where = [
            f"{NEWSLETTER_LINE_TSV} @@ {tsq}",
            "i.from_jurisdiction_id = i.jurisdiction_id",
            *date_range_where(text_day("i.week_start", True), dates, params),
            *scope,
        ]
        if count_only:
            join_j = "JOIN jurisdictions j ON j.jurisdiction_id = i.jurisdiction_id" if scope else ""
            return f"""
                SELECT count(*) AS n FROM (
                    SELECT 1 FROM weekly_edition_item i
                    {join_j}
                    WHERE {" AND ".join(where)}
                    GROUP BY i.jurisdiction_id, i.week_start
                ) x
            """, params
        cap_p = _p(max(int(cap), 1))
        sql = f"""
            WITH hit AS (
                SELECT i.jurisdiction_id, i.week_start, i.weekly_edition_item_id,
                       ts_rank({NEWSLETTER_LINE_TSV}, {tsq}) AS rank
                FROM weekly_edition_item i
                JOIN jurisdictions j ON j.jurisdiction_id = i.jurisdiction_id
                WHERE {" AND ".join(where)}
            ), best AS (
                SELECT jurisdiction_id, week_start, count(*) AS matching_lines, max(rank) AS rank,
                       (array_agg(weekly_edition_item_id ORDER BY rank DESC, weekly_edition_item_id))[1] AS item_id
                FROM hit
                GROUP BY jurisdiction_id, week_start
                ORDER BY max(rank) DESC, week_start DESC, jurisdiction_id
                LIMIT {cap_p}::int
            )
            SELECT b.jurisdiction_id, b.week_start, b.matching_lines, e.display_name, j.name AS jurisdiction_name,
                   j.state_code, j.jurisdiction_type, i.title, i.summary, i.body_name, d.decision_statement
            FROM best b
            JOIN weekly_edition_item i ON i.weekly_edition_item_id = b.item_id
            LEFT JOIN event_decision d ON i.source_kind = 'decision' AND d.event_decision_id = i.source_id
            JOIN weekly_edition e ON e.jurisdiction_id = b.jurisdiction_id AND e.week_start = b.week_start
            JOIN jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id
            ORDER BY b.rank DESC, b.week_start DESC, b.jurisdiction_id
        """
    else:
        where = ["NOT e.is_quiet", *date_range_where("e.week_start", dates, params), *scope]
        if count_only:
            join_j = "JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id" if scope else ""
            return f"""
                SELECT count(*) AS n FROM weekly_edition e
                {join_j}
                WHERE {" AND ".join(where)}
            """, params
        cap_p = _p(max(int(cap), 1))
        sql = f"""
            SELECT e.jurisdiction_id, e.week_start, NULL::bigint AS matching_lines, e.display_name,
                   j.name AS jurisdiction_name, j.state_code
            FROM weekly_edition e
            JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id
            WHERE {" AND ".join(where)}
            ORDER BY e.week_start DESC, e.jurisdiction_id
            LIMIT {cap_p}::int
        """
    return sql, params


async def newsletter_matches(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    dates: DateRange | None = None,
    cap: int = NEWSLETTER_CANDIDATE_CAP,
) -> list[dict]:
    """Past editions in scope (see ``newsletter_matches_sql``); empty when the edition tables aren't built."""
    sql, params = newsletter_matches_sql(query, state, city, dates, cap=cap)
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
    except asyncpg.exceptions.UndefinedTableError as e:
        logger.warning(f"public.weekly_edition_item not found, skipping newsletter search: {e}")
        return []
    return [dict(r) for r in rows]


NEWSLETTER_SNIPPET_SQL = """
    SELECT ts_headline('english', t.line, plainto_tsquery('english', $1::text),
                       'MaxFragments=1, MinWords=5, MaxWords=40, StartSel=<mark>, StopSel=</mark>') AS snippet
    FROM unnest($2::text[]) WITH ORDINALITY AS t (line, n)
    ORDER BY t.n
"""


async def newsletter_snippets(query: str | None, rows: list[dict]) -> list[dict]:
    """``rows`` of ``newsletter_matches`` with ``snippet``: the best line, the words in ``<mark>``. The line goes through
    the edition's own privacy filter first (#5551), as a whole: cut and marked text would hide an address from it."""
    from api.privacy_redaction import SNIPPET_FIELDS, redact_response

    if not (query and query.strip()) or not rows:
        return rows
    rows = await redact_response([dict(r) for r in rows], SNIPPET_FIELDS)
    lines = [". ".join(p for p in ((r["title"] or "").rstrip(". "), r["summary"]) if p) for r in rows]
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        marked = await conn.fetch(NEWSLETTER_SNIPPET_SQL, query.strip(), lines)
    return [{**r, "snippet": m["snippet"]} for r, m in zip(rows, marked, strict=True)]


async def count_newsletter_matches(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    dates: DateRange | None = None,
) -> int:
    """How many past editions are in scope (#4415), with no cap; 0 when the edition tables aren't built."""
    sql, params = newsletter_matches_sql(query, state, city, dates, count_only=True)
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return int(await conn.fetchval(sql, *params) or 0)
    except asyncpg.exceptions.UndefinedTableError as e:
        logger.warning(f"public.weekly_edition not found, skipping newsletter count: {e}")
        return 0


def newsletter_result(r: dict) -> "SearchResult":
    """One past edition as a search result (#4415). The link is the edition's own page."""
    week = r["week_start"]
    week_str = week.isoformat() if hasattr(week, "isoformat") else str(week)
    place = r.get("display_name") or r.get("jurisdiction_name") or ""
    lines = r.get("matching_lines")
    subtitle = " • ".join(
        p for p in (f"{lines:,} matching {'line' if lines == 1 else 'lines'}" if lines else None, place) if p
    )
    return SearchResult(
        result_type="newsletter",
        title=f"Our Town Weekly · {place.split(',')[0]} · week of {f'{week:%b} {week.day}, {week.year}' if hasattr(week, 'day') else week_str}",
        subtitle=subtitle,
        description=r.get("snippet") or "",
        url=f"/this-week/{quote(r['jurisdiction_id'], safe='')}/{week_str}",
        score=1.0,
        metadata={
            "jurisdiction_id": r["jurisdiction_id"],
            "week_start": week_str,
            "date": week_str,
            "state_code": r.get("state_code"),
            "jurisdiction": place or None,
            "matching_lines": lines,
        },
    )


async def search_newsletters_pg(
    query: str | None = None,
    state: str | None = None,
    city: str | None = None,
    limit: int = 10,
    offset: int = 0,
    dates: DateRange | None = None,
) -> list[SearchResult]:
    """Past Our Town Weekly editions as search results (``result_type='newsletter'``, #4415)."""
    try:
        # Enough rows for the page asked for, so every page the count promises has its editions.
        start = max(offset, 0)
        rows = await newsletter_matches(query, state, city, dates, cap=start + max(limit, 0))
        rows = await newsletter_snippets(query, rows[start : start + limit])
    except Exception as e:  # noqa: BLE001 - one search leg failing must not fail the whole search
        logger.error(f"PostgreSQL newsletter search error: {e}")
        return []
    results = [newsletter_result(r) for r in rows]
    logger.info(f"PostgreSQL newsletter search: {len(results)} results")
    return results
