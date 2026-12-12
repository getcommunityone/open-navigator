"""One match for topic places and data-center positions (#2403)."""

from typing import Any

import asyncpg
from loguru import logger


def jurisdiction_match_ctes(*, state_sql: str, topic_sql: str | None) -> str:
    """Map each name in ``all_name`` to one drawable government, keeping the source counts.

    Only pass internal SQL expressions (bind placeholders or the fixed data-center topic ID).
    A serving copy without topic_place_meeting can still match by name with topic_sql=None.
    """
    join = preference = ""
    if topic_sql is not None:
        join = f"""
        LEFT JOIN topic_place_meeting p
          ON p.topic_id = {topic_sql} AND p.state_code = {state_sql} AND p.jurisdiction_id = j.jurisdiction_id"""
        preference = "\n                 (p.jurisdiction_id IS NOT NULL) DESC,"
    return rf"""
    by_name AS (
        SELECT n.*,
               lower(btrim(n.jurisdiction_name)) AS exact_name,
               lower(regexp_replace(
                   regexp_replace(btrim(n.jurisdiction_name), '^(city|town|village|borough)\s+of\s+', '', 'i'),
                   '\s+(city|town|village|borough|municipality)$', '', 'i'
               )) AS norm_name,
               (lower(n.jurisdiction_name) ~ '\m(county|parish)\M') AS is_county
        FROM all_name n
    ),
    j_cand AS (
        SELECT j.jurisdiction_id,
               coalesce(nullif(btrim(j.name), ''), j.display_name) AS jname,
               lower(btrim(coalesce(nullif(btrim(j.name), ''), j.display_name))) AS exact_name,
               lower(regexp_replace(
                   regexp_replace(btrim(coalesce(nullif(btrim(j.name), ''), j.display_name)), '^(city|town|village|borough)\s+of\s+', '', 'i'),
                   '\s+(city|town|village|borough|municipality)$', '', 'i'
               )) AS norm_name,
               j.jurisdiction_type, j.geoid, j.latitude, j.longitude, j.population
        FROM jurisdictions j WHERE j.state_code = {state_sql}
          AND j.jurisdiction_type <> 'state'
          AND (
              (j.jurisdiction_type = 'county' AND j.geoid IS NOT NULL)
              OR (j.latitude IS NOT NULL AND j.longitude IS NOT NULL)
          )
    ),
    matched AS (
        SELECT DISTINCT ON (b.jurisdiction_name)
               b.*, j.jurisdiction_id, j.jname, j.jurisdiction_type, j.geoid, j.latitude, j.longitude
        FROM by_name b
        JOIN j_cand j ON b.norm_name = j.norm_name{join}
        ORDER BY b.jurisdiction_name,{preference}
                 (b.exact_name = j.exact_name) DESC,
                 CASE
                     WHEN b.is_county THEN CASE WHEN j.jurisdiction_type = 'county' THEN 0 ELSE 1 END
                     ELSE CASE j.jurisdiction_type
                         WHEN 'city' THEN 0
                         WHEN 'town' THEN 1
                         WHEN 'municipality' THEN 2
                         WHEN 'school_district' THEN 3
                         ELSE 4
                     END
                 END,
                 j.population DESC NULLS LAST,
                 j.jurisdiction_id
    )"""


async def fetch_matched_places(conn: Any, sql: str, fallback: str, *params: Any) -> list[Any]:
    """Retry without the optional tie-break only when its table is absent."""
    try:
        return await conn.fetch(sql, *params)
    except asyncpg.exceptions.UndefinedTableError as exc:
        if "topic_place_meeting" not in str(exc):
            raise
        logger.warning("topic_place_meeting unavailable; matching places by name alone")
        return await conn.fetch(fallback, *params)
