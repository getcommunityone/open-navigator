#!/usr/bin/env python3
"""
Export ``dq_jurisdiction_mapping_summary`` (+ optional counts) to JSON for the
**Jurisdiction mapping quality** admin page (``data/admin/jurisdiction_mapping_quality.json``, see ``snapshot.py``).

The file is for admins only (#4146): ``GET /api/jurisdiction-mapping/quality-snapshot`` serves it, and it must never be
written under ``web_app/public``, which is public.

Also writes capped **drill-down** lists from ``public.jurisdiction_mapping_analysis``:

- ``drilldown.unmapped`` — jurisdictions with no primary URL (sample; see ``unmapped_total``).
- ``drilldown.mapped_url_issues`` — mapped primaries failing static syntax / host heuristics (sample; see ``mapped_url_issues_total``).

Website coverage counts real governments only (``is_government``; census-designated places excluded, #2759).

**State rollups** for the entity-first dashboard (**State analysis** tab):

- ``entity_state_rollup`` — per-state totals and coverage for four slices aligned with the UI:
  ``county``, ``municipality_incorporated_city`` (cities), ``municipality_towns_and_cdp`` (towns, villages and townships),
  ``school_district``. Each value is a list of
  ``{ state_code, total_jurisdictions, with_primary_website, pct_with_primary_website }``.

- ``youtube_entity_state_rollup`` — same shape for golden YouTube channel URLs from
  ``intermediate.int_events_channels`` (counties + municipalities only):
  ``{ state_code, total_jurisdictions, with_youtube_channel, pct_with_youtube_channel }``.

- ``state_youtube_category_rollup`` — per-state YouTube URL mapping for policy categories
  (``overall``, ``public_health``, ``education``, ``transportation``) from
  ``intermediate.int_events_channels_registry`` (title/description keyword scoring).

- ``drilldown.missing_youtube`` — sample jurisdictions without ``youtube_channel_url`` in
  ``int_events_channels`` (see ``missing_youtube_total``).

- ``states`` — one row per U.S. state/territory in the ACS list: state-level ACS tiers plus whether the
  **state government** row (``jurisdiction_type = 'state'``) has a primary URL — not a rollup of cities,
  counties, or districts in that state.
  Also ``summary_by_state_population_tier`` and ``summary_by_state_income_level`` (counts of state
  governments with / without portals in each ACS tier).

Optional env caps (defaults in parentheses): ``JURIS_MAPPING_QUALITY_UNMAPPED_CAP`` (2500),
``JURIS_MAPPING_QUALITY_MAPPED_ISSUES_CAP`` (800),
``JURIS_MAPPING_QUALITY_BUCKET_DRILL_CAP`` (500 per ACS bucket for ``entity_acs_unmapped_drill``).

Requires dbt mart tables built:
  ./scripts/dbt.sh run --select jurisdiction_mapping_analysis jurisdiction_mapping_analysis_sources \\
    dq_jurisdiction_mapping_summary dq_jurisdiction_mapping_summary_municipality_places \\
    dq_jurisdiction_mapping_summary_by_acs_population_tier \\
    dq_jurisdiction_mapping_summary_by_acs_income_level

Usage (repo root):

  # State ACS parquets (once per vintage):
  .venv/bin/python scripts/datasources/census/download_census_acs_data.py --geography state --state '*' --year 2022

  .venv/bin/python -m ingestion.jurisdictions.mapping.export_quality_json

Full unmapped drill-down lists (no JSON cap, admins only): ``GET /api/jurisdiction-mapping/unmapped`` (see
``api/routes/jurisdiction_mapping.py``).

Missing YouTube channel drill-down: ``GET /api/jurisdiction-mapping/missing-youtube-channel``.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

# Repo root (…/packages/ingestion/src/ingestion/jurisdictions/mapping/<this>).
# Kept on sys.path so the lazily-imported ``scripts.discovery`` category
# classifier (still legacy) resolves when ``build_state_youtube_category_rollup``
# runs.
ROOT = Path(__file__).resolve().parents[6]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from .queries import (
    ENTITY_SLICE_WHERE,
    MISSING_YOUTUBE_ROW_SELECT,
    PAGE_ENTITY_SLICES,
    UNMAPPED_ROW_SELECT,
    YOUTUBE_ENTITY_SLICE_WHERE,
    build_missing_youtube_where_psycopg,
    build_unmapped_where_psycopg,
)
from .snapshot import QUALITY_SNAPSHOT_PATH as OUT
from .state_acs_quality import build_states_payload
from .state_youtube_category_rollup import (
    build_state_youtube_category_rollup,
)

# Capped lists for dashboard drill-down (keep JSON size reasonable; raise via env if needed).
_UNMAPPED_CAP = int(os.environ.get("JURIS_MAPPING_QUALITY_UNMAPPED_CAP", "2500"))
_MAPPED_ISSUES_CAP = int(
    os.environ.get("JURIS_MAPPING_QUALITY_MAPPED_ISSUES_CAP", "800")
)
_BUCKET_DRILL_CAP = int(os.environ.get("JURIS_MAPPING_QUALITY_BUCKET_DRILL_CAP", "500"))
_MISSING_YOUTUBE_CAP = int(
    os.environ.get("JURIS_MAPPING_QUALITY_MISSING_YOUTUBE_CAP", "2500")
)

_SUMMARY_PRIMARY_FROM_COLS = """
                       primary_from_naco,
                       primary_from_uscm,
                       primary_from_nces_directory,
                       primary_from_gsa,
                       primary_from_league,
                       primary_from_state_directory,
                       primary_from_wikidata,
                       primary_from_wikipedia,
                       {census_cog},
                       primary_from_owner_lookup,
                       primary_from_override"""

# #2919: summary marts built before the macro gained census_cog have no such column; the export then writes null
# (unknown), never 0, until dbt rebuilds them.
_CENSUS_COG_COL = "primary_from_census_cog"


def _summary_primary_from_cols(cur, table: str) -> str:
    """The primary-from columns for ``public.<table>``, with census_cog as NULL when the mart predates it."""
    # The schema the cursor reads (``gold`` when ``public`` doesn't publish the marts, #2759).
    has = _table_column_exists(cur, getattr(cur, "schema", "public"), table, _CENSUS_COG_COL)
    return _SUMMARY_PRIMARY_FROM_COLS.format(
        census_cog=_CENSUS_COG_COL if has else f"NULL::bigint AS {_CENSUS_COG_COL}"
    )


SPECIAL_DISTRICT_SUMMARY_SQL = """
    SELECT COUNT(*)::bigint AS total,
           COUNT(*) FILTER (WHERE NULLIF(TRIM(website_url), '') IS NOT NULL)::bigint AS with_website,
           COUNT(*) FILTER (WHERE is_tracked)::bigint AS tracked
    FROM public.special_districts
"""


def _special_district_summary(cur) -> dict[str, object] | None:
    """#2919: the special districts row (``public.special_districts``, #2872): districts, with a website, tracked.

    None when the relation is not published, so the page shows no row rather than zeros.
    """
    cur.execute("SELECT to_regclass('public.special_districts') IS NOT NULL AS ok")
    row = cur.fetchone()
    if not row or not row["ok"]:
        return None
    cur.execute(SPECIAL_DISTRICT_SUMMARY_SQL)
    r = cur.fetchone()
    return {
        "entity": "special_district",
        "total": int(r["total"]),
        "with_website": int(r["with_website"]),
        "tracked": int(r["tracked"]),
    }

_SUMMARY_YOUTUBE_COLS = """
                       with_youtube_channel,
                       pct_with_youtube_channel"""


def _table_column_exists(cur, schema: str, table: str, column: str) -> bool:
    cur.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
              AND column_name = %s
        ) AS ok
        """,
        (schema, table, column),
    )
    return bool(cur.fetchone()["ok"])


def _summary_youtube_select_fragment(enabled: bool) -> str:
    if not enabled:
        return ""
    return ",\n" + _SUMMARY_YOUTUBE_COLS


def _row_dicts(cur) -> list[dict[str, object]]:
    return [{k: _jsonify_value(v) for k, v in dict(r).items()} for r in cur.fetchall()]


def _fetch_unmapped_bucket_rows(
    cur,
    *,
    entity: str,
    tier_col: str,
    bucket: str,
    limit: int,
) -> list[dict[str, object]]:
    tier_kw = (
        {"acs_population_tier": bucket}
        if tier_col == "acs_population_tier"
        else {"acs_income_level": bucket}
    )
    where_sql, params = build_unmapped_where_psycopg(entity, **tier_kw)
    cur.execute(
        f"""
        {UNMAPPED_ROW_SELECT}
        FROM public.jurisdiction_mapping_analysis
        WHERE {where_sql}
        ORDER BY state_code, name
        LIMIT %s
        """,
        (*params, limit),
    )
    return _row_dicts(cur)


def _build_entity_acs_unmapped_drill(
    cur, entity_acs_by_slice: dict[str, dict[str, list[dict[str, object]]]]
) -> dict[str, dict[str, dict[str, list[dict[str, object]]]]]:
    """Per-entity ACS bucket lists — matches table missing counts (capped per bucket)."""
    out: dict[str, dict[str, dict[str, list[dict[str, object]]]]] = {}
    for slice_key in PAGE_ENTITY_SLICES:
        slice_data = entity_acs_by_slice.get(slice_key) or {}
        out[slice_key] = {"by_population_tier": {}, "by_income_level": {}}
        for list_key, tier_col in (
            ("by_population_tier", "acs_population_tier"),
            ("by_income_level", "acs_income_level"),
        ):
            for row in slice_data.get(list_key) or []:
                total = int(row.get("total_jurisdictions") or 0)
                with_url = int(row.get("with_primary_website") or 0)
                missing = max(0, total - with_url)
                if missing <= 0:
                    continue
                bucket = str(row.get("bucket") or "")
                if not bucket:
                    continue
                limit = min(_BUCKET_DRILL_CAP, missing)
                out[slice_key][list_key][bucket] = _fetch_unmapped_bucket_rows(
                    cur,
                    entity=slice_key,
                    tier_col=tier_col,
                    bucket=bucket,
                    limit=limit,
                )
    return out


def _jsonify_value(v: object) -> object:
    """Coerce psycopg2 / Postgres types to JSON-friendly values."""
    if isinstance(v, Decimal):
        if v == v.to_integral_value():
            return int(v)
        return float(v)
    return v


def _json_default(obj: object) -> float | int:
    """Fallback for ``json.dumps`` if any ``Decimal`` slips through."""
    if isinstance(obj, Decimal):
        if obj == obj.to_integral_value():
            return int(obj)
        return float(obj)
    raise TypeError(f"Object of type {type(obj).__name__!r} is not JSON serializable")


def _db_url() -> str:
    load_dotenv(ROOT / ".env")
    url = (
        (os.getenv("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
        or (os.getenv("NEON_DATABASE_URL_DEV") or "").strip()
        or (os.getenv("NEON_DATABASE_URL") or "").strip()
        or (os.getenv("DATABASE_URL") or "").strip()
    )
    if not url:
        raise RuntimeError(
            "No database URL configured: set OPEN_NAVIGATOR_DATABASE_URL, "
            "NEON_DATABASE_URL_DEV, NEON_DATABASE_URL, or DATABASE_URL."
        )
    return url


class _SchemaCursor(RealDictCursor):
    """Reads the ``dq_*`` marts from ``gold`` when the ``public`` serving schema does not publish them (#2759)."""

    schema = "public"

    def execute(self, query, vars=None):  # noqa: A002 - psycopg2 signature
        if isinstance(query, str) and self.schema != "public":
            query = query.replace("public.", f"{self.schema}.")
        return super().execute(query, vars)


def _quality_schema(conn) -> str:
    """``public`` when it serves the quality marts, else ``gold`` (the dbt build target)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT to_regclass('public.dq_jurisdiction_mapping_summary') IS NOT NULL"
        )
        return "public" if cur.fetchone()[0] else "gold"


def main() -> int:
    url = _db_url()
    conn = psycopg2.connect(url)
    _SchemaCursor.schema = _quality_schema(conn)
    try:
        with conn.cursor(cursor_factory=_SchemaCursor) as cur:
            summary_has_youtube = _table_column_exists(
                cur, "public", "dq_jurisdiction_mapping_summary", "with_youtube_channel"
            )
            analysis_has_youtube = _table_column_exists(
                cur, "public", "jurisdiction_mapping_analysis", "has_youtube_channel"
            )
            summary_youtube_sql = _summary_youtube_select_fragment(summary_has_youtube)
            if not summary_has_youtube:
                print(
                    "Note: summary marts lack with_youtube_channel — re-run dbt "
                    "dq_jurisdiction_mapping_summary+ after jurisdiction_mapping_analysis.",
                    file=sys.stderr,
                )
            if not analysis_has_youtube:
                print(
                    "Note: jurisdiction_mapping_analysis lacks has_youtube_channel — "
                    "YouTube rollups and missing-channel drill-down will be omitted.",
                    file=sys.stderr,
                )

            cur.execute(
                f"""
                SELECT jurisdiction_type::text AS jurisdiction_type,
                       total_jurisdictions,
                       with_primary_website,
                       pct_with_primary_website,
                       with_primary_url_syntax_ok,
                       pct_with_primary_url_syntax_ok,
                       with_primary_url_passes_basic_checks,
                       pct_with_primary_url_passes_basic_checks,
                       pct_syntax_ok_among_with_primary,
                       pct_basic_checks_ok_among_with_primary,
                       with_primary_url_likely_wrong_host,
                       jurisdictions_touching_naco,
                       jurisdictions_touching_uscm,
                       jurisdictions_touching_nces,
                       jurisdictions_touching_gsa,
                       jurisdictions_touching_league,
                       jurisdictions_touching_wikidata,
                       jurisdictions_touching_override,
                       {_summary_primary_from_cols(cur, 'dq_jurisdiction_mapping_summary')}{summary_youtube_sql},
                       summary_generated_at::text AS summary_generated_at
                FROM public.dq_jurisdiction_mapping_summary
                ORDER BY jurisdiction_type
                """
            )
            summary_by_type = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]
            special_district = _special_district_summary(cur)

            cur.execute(
                f"""
                SELECT municipality_place_kind::text AS municipality_place_kind,
                       total_jurisdictions,
                       with_primary_website,
                       pct_with_primary_website,
                       with_primary_url_syntax_ok,
                       pct_with_primary_url_syntax_ok,
                       with_primary_url_passes_basic_checks,
                       pct_with_primary_url_passes_basic_checks,
                       pct_syntax_ok_among_with_primary,
                       pct_basic_checks_ok_among_with_primary,
                       with_primary_url_likely_wrong_host,
                       jurisdictions_touching_naco,
                       jurisdictions_touching_uscm,
                       jurisdictions_touching_nces,
                       jurisdictions_touching_gsa,
                       jurisdictions_touching_league,
                       jurisdictions_touching_wikidata,
                       jurisdictions_touching_override,
                       {_summary_primary_from_cols(cur, 'dq_jurisdiction_mapping_summary_municipality_places')}{summary_youtube_sql},
                       summary_generated_at::text AS summary_generated_at
                FROM public.dq_jurisdiction_mapping_summary_municipality_places
                ORDER BY
                    CASE municipality_place_kind
                        WHEN 'incorporated_city' THEN 1
                        WHEN 'census_designated_place' THEN 2
                        WHEN 'incorporated_other' THEN 3
                        WHEN 'unknown' THEN 4
                        ELSE 5
                    END
                """
            )
            summary_municipality_by_place_kind = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]

            cur.execute(
                f"""
                SELECT jurisdiction_type::text AS jurisdiction_type,
                       acs_population_tier::text AS acs_population_tier,
                       total_jurisdictions,
                       with_primary_website,
                       pct_with_primary_website,
                       with_primary_url_syntax_ok,
                       pct_with_primary_url_syntax_ok,
                       with_primary_url_passes_basic_checks,
                       pct_with_primary_url_passes_basic_checks,
                       pct_syntax_ok_among_with_primary,
                       pct_basic_checks_ok_among_with_primary,
                       with_primary_url_likely_wrong_host,
                       jurisdictions_touching_naco,
                       jurisdictions_touching_uscm,
                       jurisdictions_touching_nces,
                       jurisdictions_touching_gsa,
                       jurisdictions_touching_league,
                       jurisdictions_touching_wikidata,
                       jurisdictions_touching_override,
                       {_summary_primary_from_cols(cur, 'dq_jurisdiction_mapping_summary_by_acs_population_tier')}{summary_youtube_sql},
                       summary_generated_at::text AS summary_generated_at
                FROM public.dq_jurisdiction_mapping_summary_by_acs_population_tier
                ORDER BY
                    jurisdiction_type,
                    CASE acs_population_tier
                        WHEN 'Very Large (1M+)' THEN 1
                        WHEN 'Large (250k-1M)' THEN 2
                        WHEN 'Mid (50k-250k)' THEN 3
                        WHEN 'Small (15k-50k)' THEN 4
                        WHEN 'Very Small (<15k)' THEN 5
                        ELSE 99
                    END
                """
            )
            summary_by_acs_population_tier = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]

            cur.execute(
                f"""
                SELECT jurisdiction_type::text AS jurisdiction_type,
                       acs_income_level::text AS acs_income_level,
                       total_jurisdictions,
                       with_primary_website,
                       pct_with_primary_website,
                       with_primary_url_syntax_ok,
                       pct_with_primary_url_syntax_ok,
                       with_primary_url_passes_basic_checks,
                       pct_with_primary_url_passes_basic_checks,
                       pct_syntax_ok_among_with_primary,
                       pct_basic_checks_ok_among_with_primary,
                       with_primary_url_likely_wrong_host,
                       jurisdictions_touching_naco,
                       jurisdictions_touching_uscm,
                       jurisdictions_touching_nces,
                       jurisdictions_touching_gsa,
                       jurisdictions_touching_league,
                       jurisdictions_touching_wikidata,
                       jurisdictions_touching_override,
                       {_summary_primary_from_cols(cur, 'dq_jurisdiction_mapping_summary_by_acs_income_level')}{summary_youtube_sql},
                       summary_generated_at::text AS summary_generated_at
                FROM public.dq_jurisdiction_mapping_summary_by_acs_income_level
                ORDER BY
                    jurisdiction_type,
                    CASE acs_income_level
                        WHEN 'High Earner' THEN 1
                        WHEN 'Middle Class' THEN 2
                        WHEN 'Lower Middle' THEN 3
                        WHEN 'Low Income' THEN 4
                        ELSE 99
                    END
                """
            )
            summary_by_acs_income_level = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT website_source::text AS website_source,
                       COUNT(DISTINCT jurisdiction_id)::bigint AS distinct_jurisdictions
                FROM public.jurisdiction_mapping_analysis_sources
                GROUP BY website_source
                ORDER BY distinct_jurisdictions DESC
                """
            )
            candidates_by_source = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]

            cur.execute(
                "SELECT COUNT(*)::bigint AS n FROM public.jurisdiction_mapping_analysis_sources"
            )
            n_source_rows = int(_jsonify_value(cur.fetchone()["n"]))

            cur.execute(
                """
                SELECT COUNT(*)::bigint AS n
                FROM public.jurisdiction_mapping_analysis
                WHERE NOT COALESCE(has_primary_website, FALSE)
                  AND is_government
                """
            )
            unmapped_total = int(_jsonify_value(cur.fetchone()["n"]))

            cur.execute(
                """
                SELECT COUNT(*)::bigint AS n
                FROM public.jurisdiction_mapping_analysis
                WHERE COALESCE(has_primary_website, FALSE)
                  AND is_government
                  AND (
                      COALESCE(primary_url_syntax_ok, FALSE) = FALSE
                      OR COALESCE(primary_url_likely_wrong_host, FALSE) = TRUE
                      OR COALESCE(primary_url_passes_basic_checks, FALSE) = FALSE
                  )
                """
            )
            mapped_url_issues_total = int(_jsonify_value(cur.fetchone()["n"]))

            cur.execute(
                f"""
                {UNMAPPED_ROW_SELECT}
                FROM public.jurisdiction_mapping_analysis
                WHERE NOT COALESCE(has_primary_website, FALSE)
                  AND is_government
                ORDER BY jurisdiction_type, state_code, name
                LIMIT %s
                """,
                (_UNMAPPED_CAP,),
            )
            unmapped_sample = _row_dicts(cur)

            cur.execute(
                """
                SELECT jurisdiction_id::text AS jurisdiction_id,
                       name::text AS name,
                       state_code::text AS state_code,
                       jurisdiction_type::text AS jurisdiction_type,
                       geoid::text AS geoid,
                       municipality_place_kind::text AS municipality_place_kind,
                       primary_website_url::text AS primary_website_url,
                       primary_website_source::text AS primary_website_source,
                       primary_url_syntax_ok,
                       primary_url_likely_wrong_host,
                       primary_url_passes_basic_checks
                FROM public.jurisdiction_mapping_analysis
                WHERE COALESCE(has_primary_website, FALSE)
                  AND is_government
                  AND (
                      COALESCE(primary_url_syntax_ok, FALSE) = FALSE
                      OR COALESCE(primary_url_likely_wrong_host, FALSE) = TRUE
                      OR COALESCE(primary_url_passes_basic_checks, FALSE) = FALSE
                  )
                ORDER BY primary_url_likely_wrong_host DESC NULLS LAST,
                         primary_url_syntax_ok ASC NULLS LAST,
                         jurisdiction_type,
                         state_code,
                         name
                LIMIT %s
                """,
                (_MAPPED_ISSUES_CAP,),
            )
            mapped_url_issues_sample = [
                {k: _jsonify_value(v) for k, v in dict(r).items()}
                for r in cur.fetchall()
            ]

            def _state_rollup(where_clause: str) -> list[dict[str, object]]:
                cur.execute(
                    f"""
                    SELECT state_code::text AS state_code,
                           COUNT(*)::bigint AS total_jurisdictions,
                           COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE))::bigint
                               AS with_primary_website,
                           CASE
                               WHEN COUNT(*) = 0 THEN NULL
                               ELSE ROUND(
                                   (100.0 * COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE)))
                                   / COUNT(*)::numeric,
                                   1
                               )
                           END AS pct_with_primary_website
                    FROM public.jurisdiction_mapping_analysis
                    WHERE {where_clause}
                    GROUP BY state_code
                    ORDER BY state_code
                    """
                )
                return [
                    {k: _jsonify_value(v) for k, v in dict(r).items()}
                    for r in cur.fetchall()
                ]

            def _youtube_state_rollup(where_clause: str) -> list[dict[str, object]]:
                cur.execute(
                    f"""
                    SELECT state_code::text AS state_code,
                           COUNT(*)::bigint AS total_jurisdictions,
                           COUNT(*) FILTER (WHERE COALESCE(has_youtube_channel, FALSE))::bigint
                               AS with_youtube_channel,
                           CASE
                               WHEN COUNT(*) = 0 THEN NULL
                               ELSE ROUND(
                                   (100.0 * COUNT(*) FILTER (WHERE COALESCE(has_youtube_channel, FALSE)))
                                   / COUNT(*)::numeric,
                                   1
                               )
                           END AS pct_with_youtube_channel
                    FROM public.jurisdiction_mapping_analysis
                    WHERE {where_clause}
                    GROUP BY state_code
                    ORDER BY state_code
                    """
                )
                return [
                    {k: _jsonify_value(v) for k, v in dict(r).items()}
                    for r in cur.fetchall()
                ]

            # Keys keep their old names for the page; the slices now count real governments only (#2759).
            entity_state_rollup = {
                "county": _state_rollup(ENTITY_SLICE_WHERE["counties"]),
                "municipality_incorporated_city": _state_rollup(
                    ENTITY_SLICE_WHERE["cities"]
                ),
                "municipality_towns_and_cdp": _state_rollup(
                    ENTITY_SLICE_WHERE["towns"]
                ),
                "school_district": _state_rollup(ENTITY_SLICE_WHERE["schools"]),
            }

            youtube_entity_state_rollup = (
                {
                    "county": _youtube_state_rollup(
                        YOUTUBE_ENTITY_SLICE_WHERE["counties"]
                    ),
                    "municipality_incorporated_city": _youtube_state_rollup(
                        YOUTUBE_ENTITY_SLICE_WHERE["cities"]
                    ),
                    "municipality_towns_and_cdp": _youtube_state_rollup(
                        YOUTUBE_ENTITY_SLICE_WHERE["towns"]
                    ),
                }
                if analysis_has_youtube
                else {
                    "county": [],
                    "municipality_incorporated_city": [],
                    "municipality_towns_and_cdp": [],
                }
            )

            if analysis_has_youtube:
                cur.execute(
                    """
                    SELECT COUNT(*)::bigint AS n
                    FROM public.jurisdiction_mapping_analysis
                    WHERE NOT COALESCE(has_youtube_channel, FALSE)
                      AND jurisdiction_type IN ('county', 'municipality')
                      AND is_government
                    """
                )
                missing_youtube_total = int(_jsonify_value(cur.fetchone()["n"]))

                cur.execute(
                    f"""
                    {MISSING_YOUTUBE_ROW_SELECT}
                    FROM public.jurisdiction_mapping_analysis
                    WHERE NOT COALESCE(has_youtube_channel, FALSE)
                      AND jurisdiction_type IN ('county', 'municipality')
                      AND is_government
                    ORDER BY jurisdiction_type, state_code, name
                    LIMIT %s
                    """,
                    (_MISSING_YOUTUBE_CAP,),
                )
                missing_youtube_sample = _row_dicts(cur)
            else:
                missing_youtube_total = 0
                missing_youtube_sample = []

            state_youtube_category_rollup = build_state_youtube_category_rollup(cur)

            def _state_government_mapping() -> list[dict[str, object]]:
                """One row per state government in ``jurisdiction_mapping_analysis`` (portal mapped or not)."""
                cur.execute(
                    """
                    SELECT state_code::text AS state_code,
                           jurisdiction_id::text AS jurisdiction_id,
                           1::bigint AS total_jurisdictions,
                           CASE
                               WHEN COALESCE(has_primary_website, FALSE) THEN 1
                               ELSE 0
                           END::bigint AS with_primary_website,
                           CASE
                               WHEN COALESCE(has_primary_website, FALSE) THEN 100.0
                               ELSE 0.0
                           END AS pct_with_primary_website,
                           primary_website_url::text AS primary_website_url,
                           primary_website_source::text AS primary_website_source,
                           COALESCE(n_website_candidate_rows, 0)::bigint AS n_website_candidate_rows,
                           COALESCE(has_gsa_source, FALSE) AS has_gsa_source,
                           COALESCE(has_override_source, FALSE) AS has_override_source
                    FROM public.jurisdiction_mapping_analysis
                    WHERE jurisdiction_type = 'state'
                    ORDER BY state_code
                    """
                )
                rows = [
                    {k: _jsonify_value(v) for k, v in dict(r).items()}
                    for r in cur.fetchall()
                ]

                cur.execute(
                    """
                    SELECT jurisdiction_id::text AS jurisdiction_id,
                           website_source::text AS website_source,
                           website_url::text AS website_url
                    FROM public.jurisdiction_mapping_analysis_sources
                    WHERE jurisdiction_type = 'state'
                      AND website_url IS NOT NULL
                      AND BTRIM(website_url) <> ''
                    ORDER BY jurisdiction_id, website_source, website_url
                    """
                )
                candidates_by_jid: dict[str, list[dict[str, str]]] = {}
                for r in cur.fetchall():
                    jid = str(r["jurisdiction_id"])
                    candidates_by_jid.setdefault(jid, []).append(
                        {
                            "source": str(r["website_source"]),
                            "url": str(r["website_url"]),
                        }
                    )

                for row in rows:
                    jid = str(row.get("jurisdiction_id") or "")
                    row["website_candidates"] = candidates_by_jid.get(jid, [])
                return rows

            mapping_state_governments = _state_government_mapping()

            def _acs_buckets_for_where(
                where_clause: str,
            ) -> dict[str, list[dict[str, object]]]:
                pop_order = """
                    CASE acs_population_tier
                        WHEN 'Very Large (1M+)' THEN 1
                        WHEN 'Large (250k-1M)' THEN 2
                        WHEN 'Mid (50k-250k)' THEN 3
                        WHEN 'Small (15k-50k)' THEN 4
                        WHEN 'Very Small (<15k)' THEN 5
                        ELSE 99
                    END
                """
                inc_order = """
                    CASE acs_income_level
                        WHEN 'High Earner' THEN 1
                        WHEN 'Middle Class' THEN 2
                        WHEN 'Lower Middle' THEN 3
                        WHEN 'Low Income' THEN 4
                        ELSE 99
                    END
                """

                def _rollup(tier_col: str, order_sql: str) -> list[dict[str, object]]:
                    cur.execute(
                        f"""
                        SELECT {tier_col}::text AS bucket,
                               COUNT(*)::bigint AS total_jurisdictions,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE))::bigint
                                   AS with_primary_website,
                               CASE
                                   WHEN COUNT(*) = 0 THEN NULL
                                   ELSE ROUND(
                                       (100.0 * COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE)))
                                       / COUNT(*)::numeric,
                                       1
                                   )
                               END AS pct_with_primary_website,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'naco')::bigint AS primary_from_naco,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'uscm')::bigint AS primary_from_uscm,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'nces_directory')::bigint AS primary_from_nces_directory,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'gsa')::bigint AS primary_from_gsa,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'league')::bigint AS primary_from_league,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'state_directory')::bigint AS primary_from_state_directory,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'wikidata')::bigint AS primary_from_wikidata,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'wikipedia')::bigint AS primary_from_wikipedia,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'owner_lookup')::bigint AS primary_from_owner_lookup,
                               COUNT(*) FILTER (WHERE COALESCE(has_primary_website, FALSE) AND primary_website_source = 'override')::bigint AS primary_from_override
                        FROM public.jurisdiction_mapping_analysis
                        WHERE ({where_clause}) AND {tier_col} IS NOT NULL
                        GROUP BY {tier_col}
                        ORDER BY {order_sql}
                        """
                    )
                    return [
                        {k: _jsonify_value(v) for k, v in dict(r).items()}
                        for r in cur.fetchall()
                    ]

                return {
                    "by_population_tier": _rollup("acs_population_tier", pop_order),
                    "by_income_level": _rollup("acs_income_level", inc_order),
                }

            entity_acs_by_slice = {
                key: _acs_buckets_for_where(ENTITY_SLICE_WHERE[key])
                for key in PAGE_ENTITY_SLICES
            }
            entity_acs_unmapped_drill = _build_entity_acs_unmapped_drill(
                cur, entity_acs_by_slice
            )

    finally:
        conn.close()

    state_acs_block = build_states_payload(mapping_state_governments)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database_host": url.split("@")[-1] if "@" in url else url,
        "summary_by_type": summary_by_type,
        "special_district": special_district,
        "summary_municipality_by_place_kind": summary_municipality_by_place_kind,
        "summary_by_acs_population_tier": summary_by_acs_population_tier,
        "summary_by_acs_income_level": summary_by_acs_income_level,
        "candidates_by_source": candidates_by_source,
        "n_source_detail_rows": n_source_rows,
        "sources_explained": {
            "naco": "County association directory (NACo) — https://naco.org/",
            "uscm": "Municipal directory / U.S. Conference of Mayors–style seed (USCM bronze)",
            "nces_directory": "NCES Common Core of Data school district directory",
            "gsa": "GSA .gov domain registry (local agencies)",
            "state_directory": "State government directory of local governments (state_directory)",
            "league": "State municipal league city directories (League of Cities cache)",
            "wikidata": "Wikidata P856 official website from bronze_jurisdictions_{municipalities,counties}_wikidata",
            "wikipedia": "English Wikipedia infobox website, matched on the GNIS id (#2758)",
            "census_cog": "Census list: the Census Bureau's 2022 Government Units list (Census of Governments, #2872)",
            "owner_lookup": "Owner-run, checked website lookup (#2766)",
            "override": "Curated seed jurisdiction_website_url_overrides",
        },
        "entity_state_rollup": entity_state_rollup,
        "youtube_entity_state_rollup": youtube_entity_state_rollup,
        "state_youtube_category_rollup": state_youtube_category_rollup,
        "entity_acs_by_slice": entity_acs_by_slice,
        "entity_acs_unmapped_drill": entity_acs_unmapped_drill,
        "entity_acs_bucket_drill_cap": _BUCKET_DRILL_CAP,
        "acs_vintage_year": state_acs_block.get("acs_vintage_year"),
        "acs_source": state_acs_block.get("acs_source"),
        "states": state_acs_block.get("states"),
        "summary_by_state_population_tier": state_acs_block.get(
            "summary_by_state_population_tier"
        ),
        "summary_by_state_income_level": state_acs_block.get(
            "summary_by_state_income_level"
        ),
        "state_population_tiers_explained": state_acs_block.get(
            "state_population_tiers_explained"
        ),
        "state_income_levels_explained": state_acs_block.get(
            "state_income_levels_explained"
        ),
        "drilldown": {
            "unmapped_total": unmapped_total,
            "unmapped_sample_limit": _UNMAPPED_CAP,
            "unmapped": unmapped_sample,
            "mapped_url_issues_total": mapped_url_issues_total,
            "mapped_url_issues_sample_limit": _MAPPED_ISSUES_CAP,
            "mapped_url_issues": mapped_url_issues_sample,
            "mapped_url_fields_explained": {
                "primary_url_syntax_ok": "False = primary URL fails static shape check (http(s), non-empty dotted hostname, min length). Not HTTP reachability.",
                "primary_url_likely_wrong_host": "True = hostname matches social/wiki deny heuristics (Facebook, Wikipedia, etc.) — worth human review.",
                "primary_url_passes_basic_checks": "False = fails syntax OR hits wrong-host heuristic. True = passes both static checks.",
            },
            "unmapped_context_explained": {
                "n_website_candidate_rows": "Raw website candidate rows merged from directories (still may not win source-priority primary pick).",
                "has_*_source": "True if at least one candidate row exists from that directory for this jurisdiction.",
                "acs_population_tier": "ACS B01003 size bucket when joined; null if no ACS row.",
                "acs_income_level": "ACS B19013 income bucket when joined; null if missing income.",
            },
            "missing_youtube_total": missing_youtube_total,
            "missing_youtube_sample_limit": _MISSING_YOUTUBE_CAP,
            "missing_youtube": missing_youtube_sample,
            "missing_youtube_explained": {
                "source_table": "intermediate.int_events_channels — golden verified county/municipality YouTube channel URLs.",
                "has_youtube_channel": "True when a non-blank youtube_channel_url exists for the jurisdiction (prefers is_primary).",
            },
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(payload, indent=2, default=_json_default), encoding="utf-8"
    )
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
