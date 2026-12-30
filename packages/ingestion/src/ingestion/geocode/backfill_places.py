#!/usr/bin/env python3
"""Free, idempotent nationwide geocoding backfill for ``gold.event_place``.

Reads DISTINCT geocode targets from ``<schema>.event_place`` (default ``gold``,
where the gold/public split moved it; pending/null status,
excluding ``place_type='jurisdiction_wide'``) and resolves lat/lon with two FREE,
key-less geocoders, writing the results into the additive cache table
``bronze.place_geocode_cache`` (never mutating ``event_place`` itself):

* ``place_type='street_address'`` -> US Census Bureau batch geocoder
  (:class:`ingestion.geocode.census_batch.CensusBatchGeocoder`), batched.
* place-like types in :data:`NOMINATIM_PLACE_TYPES` -> OpenStreetMap Nominatim
  (reused from ``llm.gemini.enrich_analysis_places._nominatim_geocode``) at
  1.1 s/req. Non-place extraction noise (year, currency, person, …) is skipped
  (#497).

Idempotent / resumable: targets already present in the cache are skipped, so a
re-run only processes the remainder.

Usage:
    python -m ingestion.geocode.backfill_places                 # full nationwide run
    python -m ingestion.geocode.backfill_places --source census --limit 500
    python -m ingestion.geocode.backfill_places --source nominatim --limit 20
    python -m ingestion.geocode.backfill_places --state AL
    python -m ingestion.geocode.backfill_places --source nominatim \
        --prioritize-decisions --limit 500
    python -m ingestion.geocode.backfill_places --schema gold

Configuration:
    NEON_DATABASE_URL_DEV / OPEN_NAVIGATOR_DATABASE_URL / DATABASE_URL via
    core_lib.db (resolves to the dev warehouse at localhost:5433/open_navigator).
    ``EVENT_PLACE_SCHEMA`` (or ``--schema``) names the schema holding
    ``event_place``; default ``gold``. ``public`` only serves views and no
    longer has ``event_place``.

Coverage notes:
    * The Census batch geocoder takes street addresses only; it does not
      resolve intersections, so ``intersection`` targets go to the Nominatim
      lane with every other non-address type.
    * A place that no geocoder resolves stays without coordinates. Nothing
      here ever substitutes a city or jurisdiction centroid.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from loguru import logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core_lib.db import async_session
from core_lib.logging import setup_logging
from llm.gemini.enrich_analysis_places import _nominatim_geocode

from .census_batch import CensusAddress, CensusBatchGeocoder, lookup_census_block

NOMINATIM_DELAY_S = 1.1
NOMINATIM_MAX_CONSECUTIVE_ERRORS = 5
# Census allows 10k/request, but 5k-row requests regularly outrun the read
# timeout; 1k keeps each POST well under it and a failed batch cheap to retry.
CENSUS_BATCH_SIZE = 1_000
PROGRESS_EVERY = 100

# Place-like ``event_place.place_type`` values that may hit OpenStreetMap
# Nominatim (#497). AI extraction also emits non-places (year, date, currency,
# person, fund, …); those must not consume the 1 req/s budget or put points on
# the decisions map. ``street_address`` stays on the Census lane;
# ``jurisdiction_wide`` is excluded entirely. Keep in sync with the allow-list
# filter in ``dbt_project/models/marts/event_place_geocoded.sql``.
NOMINATIM_PLACE_TYPES: frozenset[str] = frozenset(
    {
        "facility",
        "corridor",
        "neighborhood",
        "subdivision",
        "intersection",
        "city",
        "campus",
        "park",
        "bridge",
        "street",
        "region",
        "state",
        "county",
        "municipality",
        "country",
        "jurisdiction",
        "parcel",
        "school",
        "infrastructure",
        "incorporated_municipality",
        "natural_feature",
        "natural_resource",
        "development",
        "body_of_water",
        "river",
        "continent",
        "government_agency",
    }
)

DEFAULT_EVENT_PLACE_SCHEMA = "gold"
_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _nominatim_place_type_sql() -> str:
    """SQL ``IN (...)`` fragment for :data:`NOMINATIM_PLACE_TYPES` (sorted for stability)."""
    inner = ", ".join(f"'{t}'" for t in sorted(NOMINATIM_PLACE_TYPES))
    return f"ep.place_type IN ({inner})"


def resolve_schema(cli_value: str | None = None) -> str:
    """Schema holding ``event_place``: ``--schema`` > ``EVENT_PLACE_SCHEMA`` > gold.

    Validated as a bare SQL identifier because it is interpolated into SQL.
    """
    schema = (
        (cli_value or "").strip()
        or (os.getenv("EVENT_PLACE_SCHEMA") or "").strip()
        or DEFAULT_EVENT_PLACE_SCHEMA
    )
    if not _IDENTIFIER_RE.match(schema):
        raise ValueError(f"Invalid schema name: {schema!r}")
    return schema


# ---------------------------------------------------------------------------
# Geocode target (one DISTINCT query pulled from event_place).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GeocodeTarget:
    geocode_key: str
    query_text: str
    place_type: str
    street_address: str | None
    city: str | None
    state_code: str | None


def normalize_key(query: str) -> str:
    """Canonical cache key: collapsed-whitespace, lowercased query text."""
    return " ".join((query or "").split()).lower()


# ---------------------------------------------------------------------------
# Cache table DDL + upsert.
# ---------------------------------------------------------------------------

_CREATE_SCHEMA_SQL = text("CREATE SCHEMA IF NOT EXISTS bronze")

_CREATE_TABLE_SQL = text(
    """
    CREATE TABLE IF NOT EXISTS bronze.place_geocode_cache (
        geocode_key    TEXT PRIMARY KEY,
        query_text     TEXT,
        latitude       DOUBLE PRECISION,
        longitude      DOUBLE PRECISION,
        geocode_status TEXT,
        geocode_source TEXT,
        block_geoid    TEXT,
        geocoded_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """
)

_ADD_BLOCK_GEOID_COL_SQL = text(
    """
    ALTER TABLE bronze.place_geocode_cache
        ADD COLUMN IF NOT EXISTS block_geoid TEXT
    """
)

_CREATE_STATUS_IDX_SQL = text(
    """
    CREATE INDEX IF NOT EXISTS idx_place_geocode_cache_status
        ON bronze.place_geocode_cache (geocode_status)
    """
)

_CREATE_BLOCK_IDX_SQL = text(
    """
    CREATE INDEX IF NOT EXISTS idx_place_geocode_cache_block_geoid
        ON bronze.place_geocode_cache (block_geoid)
        WHERE block_geoid IS NOT NULL
    """
)

_UPSERT_SQL = text(
    """
    INSERT INTO bronze.place_geocode_cache (
        geocode_key, query_text, latitude, longitude,
        geocode_status, geocode_source, block_geoid, geocoded_at
    ) VALUES (
        :geocode_key, :query_text, :latitude, :longitude,
        :geocode_status, :geocode_source, :block_geoid, NOW()
    )
    ON CONFLICT (geocode_key) DO UPDATE SET
        query_text     = EXCLUDED.query_text,
        latitude       = EXCLUDED.latitude,
        longitude      = EXCLUDED.longitude,
        geocode_status = EXCLUDED.geocode_status,
        geocode_source = EXCLUDED.geocode_source,
        block_geoid    = COALESCE(EXCLUDED.block_geoid, bronze.place_geocode_cache.block_geoid),
        geocoded_at    = NOW()
    """
)

_UPDATE_BLOCK_SQL = text(
    """
    UPDATE bronze.place_geocode_cache
       SET block_geoid = :block_geoid
     WHERE geocode_key = :geocode_key
    """
)


# The cache key, written the same way as ``event_place_geocoded.sql`` so the
# NOT EXISTS skip here and the dbt join agree on what is already cached.
_QUERY_EXPR = "coalesce(ep.normalized_address, ep.geocode_query, ep.raw_text)"
_KEY_EXPR = f"lower(regexp_replace(trim({_QUERY_EXPR}), '\\s+', ' ', 'g'))"
_HAS_DECISION_EXPR = (
    "(jsonb_typeof(ep.linked_decision_ids) = 'array' "
    "AND jsonb_array_length(ep.linked_decision_ids) > 0)"
)

# DISTINCT pending targets. ``place_type='street_address'`` is mapped to the
# census lane; Nominatim gets only :data:`NOMINATIM_PLACE_TYPES` (and
# jurisdiction_wide is excluded entirely). DISTINCT ON keeps one row per cache
# key, preferring a row linked to a decision; the outer query orders (and
# limits) the targets.
_SELECT_TARGETS_SQL = """
    SELECT raw_key, query_text, place_type, street_address, city, state_code,
           has_decision
    FROM (
        SELECT DISTINCT ON ({key_expr})
            {key_expr}                              AS raw_key,
            {query_expr}                            AS query_text,
            ep.place_type,
            ep.street_address,
            coalesce(ep.place_city, ep.city)        AS city,
            coalesce(ep.place_state_code, ep.state_code) AS state_code,
            {has_decision_expr}                     AS has_decision
        FROM {schema}.event_place ep
        WHERE (ep.geocode_status = 'pending' OR ep.geocode_status IS NULL)
          AND ep.place_type <> 'jurisdiction_wide'
          AND {query_expr} IS NOT NULL
          AND length(trim({query_expr})) > 0
          {state_filter}
          {place_type_filter}
          {decision_filter}
          AND NOT EXISTS (
              SELECT 1 FROM bronze.place_geocode_cache c
              WHERE c.geocode_key = {key_expr}
          )
        ORDER BY {key_expr}, {has_decision_expr} DESC
    ) t
    ORDER BY {outer_order}
    {limit_clause}
"""


def build_targets_query(
    *,
    schema: str,
    source: str,
    state: str | None = None,
    limit: int | None = None,
    prioritize_decisions: bool = False,
) -> tuple[str, dict[str, object]]:
    """Build the target-selection SQL and its bind params (pure; no DB).

    ``prioritize_decisions`` restricts the run to places linked to at least one
    decision (``linked_decision_ids`` non-empty), so a ``--limit``-capped
    Nominatim run spends its requests on places the decisions map can show.
    """
    if not _IDENTIFIER_RE.match(schema):
        raise ValueError(f"Invalid schema name: {schema!r}")
    if source == "census":
        place_filter = "AND ep.place_type = 'street_address'"
    elif source == "nominatim":
        place_filter = f"AND {_nominatim_place_type_sql()}"
    elif source == "all":
        # Census lane + Nominatim allow-list; drop non-place noise and
        # jurisdiction_wide (already excluded above).
        place_filter = (
            "AND (ep.place_type = 'street_address' OR "
            f"{_nominatim_place_type_sql()})"
        )
    else:
        raise ValueError(f"Unknown source: {source!r}")

    params: dict[str, object] = {}
    state_filter = ""
    if state:
        state_filter = (
            "AND upper(coalesce(ep.place_state_code, ep.state_code)) = :state"
        )
        params["state"] = state.upper()

    decision_filter = f"AND {_HAS_DECISION_EXPR}" if prioritize_decisions else ""

    limit_clause = ""
    if limit:
        limit_clause = "LIMIT :limit"
        params["limit"] = int(limit)

    sql = _SELECT_TARGETS_SQL.format(
        schema=schema,
        key_expr=_KEY_EXPR,
        query_expr=_QUERY_EXPR,
        has_decision_expr=_HAS_DECISION_EXPR,
        state_filter=state_filter,
        place_type_filter=place_filter,
        decision_filter=decision_filter,
        outer_order="has_decision DESC, raw_key",
        limit_clause=limit_clause,
    )
    return sql, params


async def assert_source_table(session: AsyncSession, schema: str) -> None:
    """Fail loudly if ``<schema>.event_place`` does not exist."""
    result = await session.execute(
        text("SELECT to_regclass(:name) IS NOT NULL"),
        {"name": f"{schema}.event_place"},
    )
    if not result.scalar():
        raise SystemExit(
            f"{schema}.event_place does not exist. event_place lives in "
            f"'{DEFAULT_EVENT_PLACE_SCHEMA}' since the gold/public split; pass "
            "--schema or set EVENT_PLACE_SCHEMA."
        )


async def prepare_cache_table() -> None:
    async with async_session() as session:
        await session.execute(_CREATE_SCHEMA_SQL)
        await session.execute(_CREATE_TABLE_SQL)
        await session.execute(_ADD_BLOCK_GEOID_COL_SQL)
        await session.execute(_CREATE_STATUS_IDX_SQL)
        await session.execute(_CREATE_BLOCK_IDX_SQL)
    logger.success("Ensured bronze.place_geocode_cache exists")


async def fetch_targets(
    session: AsyncSession,
    *,
    source: str,
    state: str | None,
    limit: int | None,
    schema: str = DEFAULT_EVENT_PLACE_SCHEMA,
    prioritize_decisions: bool = False,
) -> list[GeocodeTarget]:
    """Pull DISTINCT, not-yet-cached geocode targets for the requested lane."""
    sql, params = build_targets_query(
        schema=schema,
        source=source,
        state=state,
        limit=limit,
        prioritize_decisions=prioritize_decisions,
    )
    result = await session.execute(text(sql), params)
    return rows_to_targets(result.mappings())


# Places named in meetings (#5463). Private homes have no query here, so they can never be sent or cached.
_MENTION_TARGETS_SQL = """
    SELECT * FROM (
    SELECT DISTINCT ON (key) key AS raw_key, geocode_query AS query_text,
           CASE WHEN street_address IS NOT NULL THEN 'street_address' ELSE 'facility' END AS place_type,
           street_address, geocode_city AS city, state_code, loaded_at
    FROM (
        SELECT *, lower(regexp_replace(trim(geocode_query), '\\s+', ' ', 'g')) AS key
        FROM bronze.bronze_meeting_place
        WHERE is_current AND NOT is_private_home AND geocode_query IS NOT NULL {state_filter}
    ) p
    WHERE NOT EXISTS (SELECT 1 FROM bronze.place_geocode_cache c WHERE c.geocode_key = p.key)
      {lane_filter}
    ORDER BY key, loaded_at DESC
    ) one
    ORDER BY loaded_at DESC, md5(raw_key)  -- newest first; a capped night is not the start of the alphabet
    {limit_clause}
"""


def build_mention_targets_query(source: str, state: str | None = None, limit: int | None = None) -> tuple[str, dict[str, object]]:
    """Targets among the places meetings mention, limited after the lane is chosen so a cap buys that many lookups."""
    lanes = {"census": "AND street_address IS NOT NULL", "nominatim": "AND street_address IS NULL", "all": ""}
    params: dict[str, object] = {}
    state_filter = limit_clause = ""
    if state:
        state_filter, params["state"] = "AND state_code = :state", state.upper()
    if limit:
        limit_clause, params["limit"] = "LIMIT :limit", int(limit)
    sql = _MENTION_TARGETS_SQL.format(state_filter=state_filter, lane_filter=lanes[source], limit_clause=limit_clause)
    return sql, params


def rows_to_targets(rows) -> list[GeocodeTarget]:
    """Map result rows to targets, de-duplicating on the normalized key."""
    targets: list[GeocodeTarget] = []
    seen: set[str] = set()
    for row in rows:
        key = normalize_key(row["query_text"])
        if not key or key in seen:
            continue
        seen.add(key)
        targets.append(
            GeocodeTarget(
                geocode_key=key,
                query_text=row["query_text"],
                place_type=row["place_type"] or "",
                street_address=row["street_address"],
                city=row["city"],
                state_code=row["state_code"],
            )
        )
    return targets


def _split_lanes(
    targets: list[GeocodeTarget],
) -> tuple[list[GeocodeTarget], list[GeocodeTarget]]:
    census = [t for t in targets if t.place_type == "street_address"]
    nominatim = [
        t for t in targets if t.place_type in NOMINATIM_PLACE_TYPES
    ]
    return census, nominatim


# ---------------------------------------------------------------------------
# Census lane.
# ---------------------------------------------------------------------------


async def _upsert_results(
    session: AsyncSession, params: list[dict[str, object]]
) -> None:
    if params:
        await session.execute(_UPSERT_SQL, params)


async def run_census(
    targets: list[GeocodeTarget],
    *,
    batch_size: int = CENSUS_BATCH_SIZE,
) -> tuple[int, int]:
    """Geocode street-address targets via the Census batch geographies endpoint.

    Returns ``(ok_count, processed_count)``.
    """
    geocoder = CensusBatchGeocoder(include_geographies=True)
    ok = 0
    processed = 0
    by_key = {t.geocode_key: t for t in targets}

    for start in range(0, len(targets), batch_size):
        chunk = targets[start : start + batch_size]
        addresses = [
            CensusAddress(
                record_id=t.geocode_key,
                # Prefer the dedicated street_address column; fall back to the
                # full query so the Census parser still gets something usable.
                street=(t.street_address or t.query_text or "").strip()[:100],
                city=(t.city or "").strip()[:50],
                state=(t.state_code or "").strip()[:2],
            )
            for t in chunk
        ]
        try:
            results = geocoder.geocode_batch(addresses)
        except Exception as exc:  # transport/network error — do NOT cache
            # A whole-batch failure is transient (DNS, timeout, 5xx). Caching
            # these as not_found would permanently skip them on resume. Leave
            # them uncached so the next run retries.
            logger.warning(
                "Census batch {}-{} transport error, leaving uncached for retry: {}",
                start,
                start + len(chunk),
                exc,
            )
            processed += len(chunk)
            continue

        params: list[dict[str, object]] = []
        seen: set[str] = set()
        for res in results:
            target = by_key.get(res.record_id)
            if target is None:
                continue
            seen.add(res.record_id)
            if res.matched and res.latitude is not None:
                ok += 1
                params.append(
                    {
                        "geocode_key": target.geocode_key,
                        "query_text": target.query_text,
                        "latitude": res.latitude,
                        "longitude": res.longitude,
                        "geocode_status": "ok",
                        "geocode_source": "census",
                        "block_geoid": res.block_geoid,
                    }
                )
            else:
                params.append(
                    {
                        "geocode_key": target.geocode_key,
                        "query_text": target.query_text,
                        "latitude": None,
                        "longitude": None,
                        "geocode_status": "not_found",
                        "geocode_source": "census",
                        "block_geoid": None,
                    }
                )
        # Any input the service silently dropped -> record as not_found so the
        # run stays idempotent (we never retry it endlessly).
        for target in chunk:
            if target.geocode_key not in seen:
                params.append(
                    {
                        "geocode_key": target.geocode_key,
                        "query_text": target.query_text,
                        "latitude": None,
                        "longitude": None,
                        "geocode_status": "not_found",
                        "geocode_source": "census",
                        "block_geoid": None,
                    }
                )

        async with async_session() as session:
            await _upsert_results(session, params)
        processed += len(chunk)
        logger.info(
            "Census progress: {}/{} processed, {} matched",
            processed,
            len(targets),
            ok,
        )
    return ok, processed


# ---------------------------------------------------------------------------
# Nominatim lane.
# ---------------------------------------------------------------------------


async def run_nominatim(
    targets: list[GeocodeTarget],
    *,
    delay_s: float = NOMINATIM_DELAY_S,
    progress_every: int = PROGRESS_EVERY,
    max_consecutive_errors: int = NOMINATIM_MAX_CONSECUTIVE_ERRORS,
    require_street: bool = False,
    block_lookup: Callable[[float, float], str | None] | None = None,
) -> tuple[int, int]:
    """Geocode non-street-address targets via Nominatim at ``delay_s``/req.

    Only a real "no result" is cached as ``not_found``; a transport or HTTP
    error leaves the target uncached so a later run retries it.

    ``require_street``: a hit with no street is a town or a region, whose center is never used (#5463).

    Returns ``(ok_count, processed_count)``.
    """
    ok = 0
    processed = 0
    consecutive_errors = 0
    pending: list[dict[str, object]] = []

    async def _flush() -> None:
        if pending:
            async with async_session() as session:
                await _upsert_results(session, list(pending))
            pending.clear()

    for target in targets:
        transient = False
        try:
            geo = _nominatim_geocode(
                target.query_text,
                city=target.city or "",
                state=target.state_code or "",
                country="us",
                raise_on_error=True,
            )
            consecutive_errors = 0
        except Exception as exc:  # transport/network error — do NOT cache
            # The text and the error's URL can hold a home address (#5560): log the place in the list instead.
            logger.warning("Nominatim error for target {} of {}: {}", processed + 1, len(targets), type(exc).__name__)
            geo = None
            transient = True
            consecutive_errors += 1
        time.sleep(delay_s)

        if consecutive_errors >= max_consecutive_errors:
            # The service is refusing or down: stop instead of hammering it
            # (usage policy) and leave the rest uncached for a later run.
            logger.error(
                "Nominatim: {} consecutive transport errors; stopping after {} "
                "of {} targets",
                consecutive_errors,
                processed + 1,
                len(targets),
            )
            break

        if transient:
            # Leave uncached so the next run retries; only genuine no-match
            # (geo is None without an exception) is recorded as not_found.
            processed += 1
            if processed % progress_every == 0:
                await _flush()
            continue

        if geo and geo.get("latitude") is not None and (geo.get("street") or not require_street):
            ok += 1
            block_geoid: str | None = None
            if block_lookup is not None and geo.get("longitude") is not None:
                try:
                    block_geoid = block_lookup(float(geo["latitude"]), float(geo["longitude"]))
                except (OSError, ValueError) as exc:
                    logger.warning(
                        "Census block lookup failed for target {} of {}; keeping lat/lon without block: {}",
                        processed + 1,
                        len(targets),
                        type(exc).__name__,
                    )
            pending.append(
                {
                    "geocode_key": target.geocode_key,
                    "query_text": target.query_text,
                    "latitude": geo["latitude"],
                    "longitude": geo["longitude"],
                    "geocode_status": "ok",
                    "geocode_source": "nominatim",
                    "block_geoid": block_geoid,
                }
            )
        else:
            pending.append(
                {
                    "geocode_key": target.geocode_key,
                    "query_text": target.query_text,
                    "latitude": None,
                    "longitude": None,
                    "geocode_status": "not_found",
                    "geocode_source": "nominatim",
                    "block_geoid": None,
                }
            )
        processed += 1
        if processed % progress_every == 0:
            await _flush()
            logger.info(
                "Nominatim progress: {}/{} processed, {} matched",
                processed,
                len(targets),
                ok,
            )
    await _flush()
    return ok, processed


# ---------------------------------------------------------------------------
# 2020 Census block backfill for already-cached coordinates (#5580).
# ---------------------------------------------------------------------------


def build_block_backfill_query(limit: int | None = None) -> tuple[str, dict[str, object]]:
    """Select already-geocoded cache rows missing a 15-digit 2020 Census block GEOID."""
    params: dict[str, object] = {}
    limit_clause = ""
    if limit:
        limit_clause = "LIMIT :limit"
        params["limit"] = int(limit)
    sql = f"""
        SELECT geocode_key, latitude, longitude
        FROM bronze.place_geocode_cache
        WHERE geocode_status = 'ok'
          AND latitude IS NOT NULL
          AND longitude IS NOT NULL
          AND block_geoid IS NULL
        ORDER BY geocoded_at DESC, geocode_key
        {limit_clause}
    """
    return sql, params


async def backfill_blocks(
    *,
    limit: int | None = None,
    delay_s: float = 0.0,
    progress_every: int = PROGRESS_EVERY,
    max_consecutive_errors: int = NOMINATIM_MAX_CONSECUTIVE_ERRORS,
    block_lookup: Callable[[float, float], str | None] = lookup_census_block,
) -> tuple[int, int]:
    """Populate ``block_geoid`` on cached ``geocode_status = 'ok'`` rows lacking one."""
    sql, params = build_block_backfill_query(limit=limit)
    async with async_session() as session:
        rows = list((await session.execute(text(sql), params)).mappings())
    if not rows:
        logger.info("Block backfill: every cached place with coordinates already has a block_geoid.")
        return 0, 0

    ok = 0
    processed = 0
    consecutive_errors = 0
    pending: list[dict[str, object]] = []

    async def _flush() -> None:
        if pending:
            async with async_session() as session:
                await session.execute(_UPDATE_BLOCK_SQL, list(pending))
            pending.clear()

    for row in rows:
        try:
            block_geoid = block_lookup(float(row["latitude"]), float(row["longitude"]))
            consecutive_errors = 0
        except (OSError, ValueError) as exc:
            logger.warning("Census block lookup error for row {} of {}: {}", processed + 1, len(rows), type(exc).__name__)
            consecutive_errors += 1
            if consecutive_errors >= max_consecutive_errors:
                logger.error(
                    "Block backfill: {} consecutive errors; stopping after {} of {} rows",
                    consecutive_errors,
                    processed + 1,
                    len(rows),
                )
                break
            processed += 1
            continue
        if delay_s > 0:
            await asyncio.sleep(delay_s)

        if block_geoid:
            ok += 1
            pending.append({"geocode_key": row["geocode_key"], "block_geoid": block_geoid})
        processed += 1
        if processed % progress_every == 0:
            await _flush()
            logger.info("Block backfill progress: {}/{} processed, {} resolved", processed, len(rows), ok)
    await _flush()
    return ok, processed


# ---------------------------------------------------------------------------
# Orchestration / CLI.
# ---------------------------------------------------------------------------


async def _run(args: argparse.Namespace) -> None:
    schema = resolve_schema(args.schema)
    await prepare_cache_table()

    if args.backfill_blocks:
        ok, processed = await backfill_blocks(limit=args.limit)
        logger.success("Block backfill complete: {} of {} resolved", ok, processed)
        return

    if args.places == "mentions":
        sql, params = build_mention_targets_query(args.source, args.state, args.limit)
        async with async_session() as session:
            targets = rows_to_targets((await session.execute(text(sql), params)).mappings())
        census_targets, nominatim_targets = _split_lanes(targets)
        census_ok = (await run_census(census_targets, batch_size=args.census_batch_size))[0] if census_targets else 0
        nominatim_ok = (
            (await run_nominatim(nominatim_targets, require_street=True, block_lookup=lookup_census_block))[0]
            if nominatim_targets
            else 0
        )
        logger.success("Meeting places: {} targets, {} geocoded", len(targets), census_ok + nominatim_ok)
        return

    async with async_session() as session:
        await assert_source_table(session, schema)
        targets = await fetch_targets(
            session,
            source=args.source,
            state=args.state,
            limit=args.limit,
            schema=schema,
            prioritize_decisions=args.prioritize_decisions,
        )
    logger.info(
        "Fetched {} not-yet-cached geocode targets from {}.event_place",
        len(targets),
        schema,
    )
    if not targets:
        logger.warning(
            "No geocode targets in {}.event_place for source={} state={} "
            "prioritize_decisions={}: every pending place is already in "
            "bronze.place_geocode_cache (or none match the filters). Nothing to do.",
            schema,
            args.source,
            args.state or "any",
            args.prioritize_decisions,
        )
        return

    census_targets, nominatim_targets = _split_lanes(targets)

    census_ok = nominatim_ok = 0
    if args.source in ("all", "census") and census_targets:
        logger.info("Census lane: {} street-address targets", len(census_targets))
        census_ok, _ = await run_census(
            census_targets, batch_size=args.census_batch_size
        )
        logger.success("Census lane done: {} geocoded ok", census_ok)
    if args.source in ("all", "nominatim") and nominatim_targets:
        logger.info(
            "Nominatim lane: {} targets (~{:.1f} min at {}s/req)",
            len(nominatim_targets),
            len(nominatim_targets) * NOMINATIM_DELAY_S / 60.0,
            NOMINATIM_DELAY_S,
        )
        nominatim_ok, _ = await run_nominatim(
            nominatim_targets, block_lookup=lookup_census_block
        )
        logger.success("Nominatim lane done: {} geocoded ok", nominatim_ok)

    logger.success(
        "Backfill complete: census ok={}, nominatim ok={}",
        census_ok,
        nominatim_ok,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Free idempotent geocoding backfill into bronze.place_geocode_cache"
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="Cap targets (smoke runs)"
    )
    parser.add_argument(
        "--source",
        choices=["all", "census", "nominatim"],
        default="all",
        help="Which geocoder lane(s) to run",
    )
    parser.add_argument(
        "--places",
        choices=["event_place", "mentions"],
        default="event_place",
        help="mentions: the places meetings mention (bronze_meeting_place)",
    )
    parser.add_argument(
        "--backfill-blocks",
        action="store_true",
        help="Populate 15-digit 2020 Census block_geoid on already-cached ok rows missing one",
    )
    parser.add_argument("--state", default=None, help="2-letter state filter (e.g. AL)")
    parser.add_argument(
        "--prioritize-decisions",
        action="store_true",
        help="Only places linked to at least one decision (linked_decision_ids)",
    )
    parser.add_argument(
        "--schema",
        default=None,
        help=(
            "Schema holding event_place (default: $EVENT_PLACE_SCHEMA or "
            f"{DEFAULT_EVENT_PLACE_SCHEMA})"
        ),
    )
    parser.add_argument(
        "--census-batch-size",
        type=int,
        default=CENSUS_BATCH_SIZE,
        help=f"Addresses per Census request (max 10000; default {CENSUS_BATCH_SIZE})",
    )
    return parser


def main() -> None:
    setup_logging()
    args = build_parser().parse_args()
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
