"""Jurisdictions Discover hasn't found a YouTube channel for: the rows behind the Discover failed badge (#1592).

A jurisdiction is a miss when it is in the Discover denominator, has no channel and we hold no meeting video for it
(``held_places``, #4228), the same test ``pipeline_stage_report`` uses for the Discover row. With no ``q``/``entity``/``status`` filter, ``total``
equals that row's failed count for the same cohort and state.

Since #3947 the denominator is the one #3072 gave the report: ``public.jurisdictions`` governments of four
types (counties, cities, townships, school districts), where ``is_government`` is true or the place has a
website or a known channel. A channel counts from the scraped bronze row (``youtube_channel_id`` or
``youtube_channel_url``) or from ``intermediate.int_events_channels``. When ``public.jurisdictions`` is absent
(a minimal database), the legacy two-table scraped query runs instead, as the report's own fallback does.

``never_searched`` means no finished search is stamped (``channel_checked_at``), the same test behind the row's "not
searched yet" count. The May 2026 handle guesses (``youtube_channel_checks`` with no stamp) were not a search.

Every value shown comes from the scraped row: no status or reason is inferred beyond what it records.
"""

from __future__ import annotations

from typing import Any

from loguru import logger

from api.batch_jobs.discover_places import governments_sql
from api.batch_jobs.held_places import held_places_sql, recent_only_cohort

ENTITIES = ("counties", "cities", "townships", "school_districts", "special_districts")

# Older links and the legacy scraped table name municipalities; they are the cities type (#3947).
ENTITY_ALIASES = {"municipalities": "cities"}

# public.jurisdictions.jurisdiction_type -> entity, as pipeline_stage_report maps them (#3072).
_JTYPE_ENTITY = {
    "county": "counties",
    "city": "cities",
    "town": "townships",
    "school_district": "school_districts",
    "special_district": "special_districts",
}

# Scraped bronze table per jurisdiction_type. Counties and cities are required (the report fails over to the
# legacy query without them); townships and school districts join only when their table has channel columns.
_SCRAPED_TABLES = (
    ("county", "bronze_jurisdictions_counties_scraped", True),
    ("city", "bronze_jurisdictions_municipalities_scraped", True),
    ("town", "bronze_jurisdictions_townships_scraped", False),
    ("school_district", "bronze_jurisdictions_school_districts_scraped", False),
    ("special_district", "bronze_jurisdictions_special_districts_scraped", False),
)

STATUSES = (
    "never_searched",
    "candidates_unaccepted",
    "site_error",
    "searched_no_match",
)

STATUS_LABELS = {
    "never_searched": "Never searched",
    "candidates_unaccepted": "Candidates found, none accepted",
    "site_error": "Website could not be read",
    "searched_no_match": "Searched, no channel found",
}

# Fixed allow-list: no request text reaches ORDER BY.
SORT_COLUMNS = {
    "state_code": "state_code",
    "name": "name",
    "entity": "entity",
    "status": "status",
    "last_checked_at": "last_checked_at",
    "candidate_count": "candidate_count",
    "checks_count": "checks_count",
}

_BASE = """
WITH scraped AS (
    SELECT s.usps, s.geoid, s.homepage_url, s.discovered_at, {checked_counties} AS channel_checked_at, s.payload,
           'counties' AS entity
      FROM bronze.bronze_jurisdictions_counties_scraped s
     WHERE COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL
    UNION ALL
    SELECT s.usps, s.geoid, s.homepage_url, s.discovered_at, {checked_municipalities} AS channel_checked_at, s.payload,
           'cities' AS entity
      FROM bronze.bronze_jurisdictions_municipalities_scraped s
     WHERE COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL
),
base AS (
    SELECT
        s.usps AS state_code,
        s.geoid,
        s.entity,
        COALESCE(j.jurisdiction_id, '') AS jurisdiction_id,
        COALESCE(j.name, s.payload->'jurisdiction'->>'name', '') AS name,
        COALESCE(s.homepage_url, '') AS website_url,
        s.channel_checked_at AS last_checked_at,
        s.discovered_at,
        CASE WHEN jsonb_typeof(s.payload->'youtube_channels') = 'array'
             THEN jsonb_array_length(s.payload->'youtube_channels') ELSE 0 END AS candidate_count,
        CASE WHEN jsonb_typeof(s.payload->'youtube_channel_checks') = 'array'
             THEN jsonb_array_length(s.payload->'youtube_channel_checks') ELSE 0 END AS checks_count,
        COALESCE(NULLIF(BTRIM(s.payload->>'homepage_rescan_error'), ''),
                 NULLIF(BTRIM(s.payload->>'error'), ''), '') AS last_error
    FROM scraped s
    {join}
    WHERE COALESCE(s.usps, '') <> ''
      {cohort}
      AND (%(states)s::text[] IS NULL OR s.usps = ANY(%(states)s))
      AND (%(state)s::text IS NULL OR s.usps = %(state)s)
),
classified AS (
    SELECT b.*,
        CASE
            WHEN b.last_checked_at IS NULL{unstamped} THEN 'never_searched'
            WHEN b.candidate_count > 0 THEN 'candidates_unaccepted'
            WHEN b.last_error <> '' THEN 'site_error'
            ELSE 'searched_no_match'
        END AS status
    FROM base b
)
"""

# The cohort path joins int_jurisdictions the same way pipeline_stage_report does, so the counts match.
_JOIN_COHORT = (
    "JOIN intermediate.int_jurisdictions j ON j.geoid = s.geoid AND j.state_code = s.usps"
)
# Without a cohort the report counts scraped rows only; pick one jurisdiction per row so none duplicate.
_JOIN_ALL = """LEFT JOIN LATERAL (
        SELECT ij.jurisdiction_id, ij.name
          FROM intermediate.int_jurisdictions ij
         WHERE ij.geoid = s.geoid AND ij.state_code = s.usps
         ORDER BY ij.jurisdiction_id
         LIMIT 1
    ) j ON true"""


# The legacy query below names its tables counties and municipalities; it labels municipalities rows cities.
_CHECKED = "s.channel_checked_at"
_NO_CHECKED = "NULL::timestamptz"


def _unstamped(has_stamp: bool) -> str:
    """Extra test for ``never_searched`` when the scraped table has no stamp column: any recorded check counts."""
    return "" if has_stamp else " AND b.checks_count = 0"


def build_sql(*, with_cohort: bool, checked: frozenset[str] = frozenset(("counties", "municipalities"))) -> str:
    """``checked`` names the entities whose scraped table has ``channel_checked_at``.

    Discover adds that column on its first run (``scrapers.youtube.discover_progress``), so a rebuilt table can
    lack it; a read-only page must not add it, so the date shows as unknown instead. This is the legacy
    two-table query, used only when ``public.jurisdictions`` is absent; it labels municipalities as cities.
    """
    return _BASE.format(
        checked_counties=_CHECKED if "counties" in checked else _NO_CHECKED,
        checked_municipalities=_CHECKED if "municipalities" in checked else _NO_CHECKED,
        join=_JOIN_COHORT if with_cohort else _JOIN_ALL,
        cohort="AND j.jurisdiction_id = ANY(%(jids)s)" if with_cohort else "",
        unstamped=_unstamped({"counties", "municipalities"} <= checked),
    )


def _entities_with_checked_column(conn: Any) -> frozenset[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name FROM information_schema.columns
             WHERE table_schema = 'bronze' AND column_name = 'channel_checked_at'
               AND table_name IN ('bronze_jurisdictions_counties_scraped',
                                  'bronze_jurisdictions_municipalities_scraped')
            """
        )
        names = {r[0] for r in cur.fetchall()}
    return frozenset(e for e in ("counties", "municipalities") if f"bronze_jurisdictions_{e}_scraped" in names)


_CLASSIFIED = """,
classified AS (
    SELECT b.*,
        CASE
            WHEN b.last_checked_at IS NULL{unstamped} THEN 'never_searched'
            WHEN b.candidate_count > 0 THEN 'candidates_unaccepted'
            WHEN b.last_error <> '' THEN 'site_error'
            ELSE 'searched_no_match'
        END AS status
    FROM base b
)
"""


def build_jurisdictions_sql(
    scraped_cols: dict[str, set[str]], held_sql: str, govs_sql: str | None = None, *, recent_only: bool = False
) -> str:
    """The #3072 denominator: governments of five types, less those with a channel.

    ``govs_sql`` is ``governments_sql`` (``public.jurisdictions`` plus special districts, #4557); without it the
    list reads ``public.jurisdictions`` alone.

    ``scraped_cols`` maps each scraped bronze table name to the columns it has. A column a table lacks reads as
    unknown (NULL); a township or school district table without both channel columns is left out, exactly as
    ``pipeline_stage_report`` leaves it out, so the two counts agree. The join to the scraped rows is the
    report's own (``jtype``, ``usps``, ``geoid``) so ``total`` equals the badge. ``held_sql`` is ``held_places_sql``.
    With ``recent_only`` a channel on file doesn't make a place found; ``held_sql`` alone does (#5079).
    """
    found = "h.jurisdiction_id IS NOT NULL"
    if not recent_only:
        found = f"COALESCE(s.has_ch, false) OR c.jurisdiction_id IS NOT NULL OR {found}"
    legs = []
    for jtype, table, required in _SCRAPED_TABLES:
        cols = scraped_cols.get(table, set())
        if not required and not {"youtube_channel_id", "youtube_channel_url"}.issubset(cols):
            continue

        def col(name: str, cast: str) -> str:
            return name if name in cols else f"NULL::{cast}"

        legs.append(
            f"""
    SELECT '{jtype}'::text AS jtype, usps, geoid,
           (COALESCE(NULLIF(youtube_channel_id, ''), NULLIF(youtube_channel_url, '')) IS NOT NULL) AS has_ch,
           {col("homepage_url", "text")} AS homepage_url,
           {col("discovered_at", "timestamptz")} AS discovered_at,
           {col("channel_checked_at", "timestamptz")} AS channel_checked_at,
           {col("payload", "jsonb")} AS payload
      FROM bronze.{table}"""
        )
    entity_case = "CASE j.jurisdiction_type " + " ".join(
        f"WHEN '{k}' THEN '{v}'" for k, v in _JTYPE_ENTITY.items()
    ) + " END"
    types = ", ".join(f"'{k}'" for k in _JTYPE_ENTITY)
    union = "\n    UNION ALL".join(legs)
    stamped = all("channel_checked_at" in scraped_cols.get(t, set()) for _, t, required in _SCRAPED_TABLES if required)
    classified = _CLASSIFIED.format(unstamped=_unstamped(stamped))
    return f"""
WITH scraped AS ({union}
),
known_ch AS (
    SELECT DISTINCT jurisdiction_id FROM intermediate.int_events_channels WHERE jurisdiction_id IS NOT NULL
),
held AS (
    {held_sql}
),
govs AS (
    {govs_sql or "SELECT * FROM public.jurisdictions"}
),
base AS (
    SELECT
        j.state_code,
        j.geoid,
        {entity_case} AS entity,
        j.jurisdiction_id,
        COALESCE(NULLIF(j.name, ''), s.payload->'jurisdiction'->>'name', '') AS name,
        COALESCE(NULLIF(s.homepage_url, ''), NULLIF(j.website_url, ''), '') AS website_url,
        s.channel_checked_at AS last_checked_at,
        s.discovered_at,
        CASE WHEN jsonb_typeof(s.payload->'youtube_channels') = 'array'
             THEN jsonb_array_length(s.payload->'youtube_channels') ELSE 0 END AS candidate_count,
        CASE WHEN jsonb_typeof(s.payload->'youtube_channel_checks') = 'array'
             THEN jsonb_array_length(s.payload->'youtube_channel_checks') ELSE 0 END AS checks_count,
        COALESCE(NULLIF(BTRIM(s.payload->>'homepage_rescan_error'), ''),
                 NULLIF(BTRIM(s.payload->>'error'), ''), '') AS last_error
    FROM govs j
    LEFT JOIN scraped s ON s.jtype = j.jurisdiction_type AND s.usps = j.state_code AND s.geoid = j.geoid
    LEFT JOIN known_ch c ON c.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN held h ON h.jurisdiction_id = j.jurisdiction_id
    WHERE j.jurisdiction_type IN ({types})
      AND COALESCE(j.state_code, '') <> ''
      AND (COALESCE(j.is_government, false) OR NULLIF(j.website_url, '') IS NOT NULL
           OR COALESCE(s.has_ch, false) OR c.jurisdiction_id IS NOT NULL OR h.jurisdiction_id IS NOT NULL)
      AND NOT ({found})
      AND (%(jids)s::text[] IS NULL OR j.jurisdiction_id = ANY(%(jids)s))
      AND (%(states)s::text[] IS NULL OR j.state_code = ANY(%(states)s))
      AND (%(state)s::text IS NULL OR j.state_code = %(state)s)
){classified}"""


def _scraped_columns(conn: Any) -> dict[str, set[str]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name, column_name FROM information_schema.columns
             WHERE table_schema = 'bronze' AND table_name = ANY(%s)
            """,
            ([t for _, t, _ in _SCRAPED_TABLES],),
        )
        out: dict[str, set[str]] = {}
        for t, c in cur.fetchall():
            out.setdefault(str(t), set()).add(str(c))
    return out


def _has_jurisdictions_denominator(conn: Any) -> bool:
    """True when the tables the #3072 query reads all exist (else the report also falls back)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT to_regclass('public.jurisdictions') IS NOT NULL"
            " AND to_regclass('intermediate.int_events_channels') IS NOT NULL"
            " AND to_regclass('bronze.bronze_jurisdictions_counties_scraped') IS NOT NULL"
            " AND to_regclass('bronze.bronze_jurisdictions_municipalities_scraped') IS NOT NULL"
        )
        return bool(cur.fetchone()[0])


def _like_escape(text: str) -> str:
    """Make ``%`` and ``_`` in a search match literally (paired with ``ESCAPE '\\'``)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _iso(v: Any) -> str:
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else ""


def discover_misses(
    conn: Any,
    *,
    cohort: str | None = None,
    state: str | None = None,
    entity: str | None = None,
    status: str | None = None,
    q: str | None = None,
    sort: str = "last_checked_at",
    direction: str = "asc",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Missing-channel jurisdictions for one cohort and state, with per-status and per-entity counts."""
    from api.batch_jobs.batch_job_db import _stage_report_filters

    ent = (entity or "").strip().lower() or None
    ent = ENTITY_ALIASES.get(ent, ent) if ent else None
    if ent is not None and ent not in ENTITIES:
        raise ValueError(f"Unknown entity {entity!r}; supported: {', '.join(ENTITIES)}")
    stat = (status or "").strip().lower() or None
    if stat is not None and stat not in STATUSES:
        raise ValueError(f"Unknown status {status!r}; supported: {', '.join(STATUSES)}")
    sort_col = SORT_COLUMNS.get((sort or "").strip())
    if sort_col is None:
        raise ValueError(f"Unknown sort {sort!r}; supported: {', '.join(SORT_COLUMNS)}")
    dir_sql = "DESC" if (direction or "").lower() == "desc" else "ASC"
    st = (state or "").strip().upper() or None
    cohort_norm = (cohort or "").strip().lower() or "all"

    jids, states = _stage_report_filters(cohort, conn)
    payload: dict[str, Any] = {
        "cohort": cohort_norm,
        "state": st or "",
        "total": 0,
        "status_counts": {k: 0 for k in STATUSES},
        "status_labels": dict(STATUS_LABELS),
        "entity_counts": {k: 0 for k in ENTITIES},
        "rows": [],
    }
    if jids is not None and not jids:
        return payload  # cohort resolved to no jurisdictions: nothing to show
    if st is None:
        # The ALL row on the dashboard sums only the states the report lists (those that have entered the
        # video pipeline), so read that same list from the lightweight helper (#1658) rather than running
        # the full multi-stage report.
        from api.batch_jobs.batch_job_db import pipeline_report_states

        report_states = pipeline_report_states(conn, cohort=cohort, _filters=(jids, states))
        states = [x for x in report_states if states is None or x in states]
        if not states:
            return payload

    params: dict[str, Any] = {
        "jids": jids,
        "states": states,
        "state": st,
        "entity": ent,
        "status": stat,
        "q": f"%{_like_escape(q.strip())}%" if q and q.strip() else None,
        "limit": int(limit),
        "offset": int(offset),
    }
    filt = """
        WHERE (%(entity)s::text IS NULL OR entity = %(entity)s)
          AND (%(status)s::text IS NULL OR status = %(status)s)
          AND (%(q)s::text IS NULL OR name ILIKE %(q)s ESCAPE '\\' OR jurisdiction_id ILIKE %(q)s ESCAPE '\\'
               OR geoid ILIKE %(q)s ESCAPE '\\' OR website_url ILIKE %(q)s ESCAPE '\\')
    """

    def _fill(cte: str) -> None:
        payload["total"] = 0
        payload["status_counts"] = {k: 0 for k in STATUSES}
        payload["entity_counts"] = {k: 0 for k in ENTITIES}
        payload["rows"] = []
        with conn.cursor() as cur:
            # Facet counts ignore the entity/status/q filters so the chips always show the whole scope.
            cur.execute(cte + "SELECT status, entity, COUNT(*)::int FROM classified GROUP BY 1, 2", params)
            for s_val, e_val, n in cur.fetchall():
                payload["status_counts"][str(s_val)] = payload["status_counts"].get(str(s_val), 0) + int(n)
                payload["entity_counts"][str(e_val)] = payload["entity_counts"].get(str(e_val), 0) + int(n)
            cur.execute(cte + "SELECT COUNT(*)::int FROM classified" + filt, params)
            payload["total"] = int(cur.fetchone()[0])
            cur.execute(
                cte
                + """
                SELECT jurisdiction_id, geoid, state_code, name, entity, website_url, status,
                       last_checked_at, discovered_at, candidate_count, checks_count, last_error
                  FROM classified"""
                + filt
                # Unknown values sort to the end either way; entity and geoid make the order total so paging is stable.
                + f" ORDER BY {sort_col} {dir_sql} NULLS {'LAST' if dir_sql == 'DESC' else 'FIRST'},"
                + " state_code, name, entity, geoid, jurisdiction_id"
                + " LIMIT %(limit)s OFFSET %(offset)s",
                params,
            )
            for r in cur.fetchall():
                payload["rows"].append(
                    {
                        "jurisdiction_id": r[0] or "",
                        "geoid": r[1] or "",
                        "state_code": r[2] or "",
                        "name": r[3] or "",
                        "entity": r[4] or "",
                        "website_url": r[5] or "",
                        "status": r[6] or "",
                        "last_checked_at": _iso(r[7]),
                        "discovered_at": _iso(r[8]),
                        "candidate_count": int(r[9] or 0),
                        "checks_count": int(r[10] or 0),
                        "last_error": (r[11] or "")[:500],
                    }
                )

    legacy = build_sql(with_cohort=jids is not None, checked=_entities_with_checked_column(conn))
    if not _has_jurisdictions_denominator(conn):
        _fill(legacy)
        return payload
    try:
        recent_only = recent_only_cohort(cohort)
        _fill(
            build_jurisdictions_sql(
                _scraped_columns(conn),
                held_places_sql(conn, recent_only=recent_only),
                governments_sql(conn),
                recent_only=recent_only,
            )
        )
    except Exception as exc:  # noqa: BLE001 - mirror pipeline_stage_report: any failure means the older schema
        # The report falls back to the two scraped tables when its public.jurisdictions query fails (a missing
        # column, say), so the drilldown does the same and the two counts still agree.
        logger.debug("discover-misses public.jurisdictions query fell back to scraped tables: {}", exc)
        conn.rollback()
        _fill(legacy)
    return payload
