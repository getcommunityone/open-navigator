"""Record each jurisdiction a Discover run tries, so the dashboard's Last activity moves during a run (#770).

``channel_checked_at`` on the scraped-jurisdiction tables means the site check and the YouTube search
are both done (#3693). It is also stamped when a channel's videos are loaded.
``site_checked_at`` is set when the website check finishes, including when the search is skipped because
the allowance is spent. A restart uses it to skip that fetch and still queue the search.
``discovered_at`` keeps its own meaning (when the channel was found) and is never touched here.

A stamp that fails logs a warning and returns; it never stops a run.
"""

from __future__ import annotations

from typing import Any

from loguru import logger

COUNTIES_TABLE = "bronze.bronze_jurisdictions_counties_scraped"
MUNICIPALITIES_TABLE = "bronze.bronze_jurisdictions_municipalities_scraped"
TOWNSHIPS_TABLE = "bronze.bronze_jurisdictions_townships_scraped"
SCHOOL_DISTRICTS_TABLE = "bronze.bronze_jurisdictions_school_districts_scraped"
# Special districts are not in int_jurisdictions, so their progress rows carry jurisdiction_id and are made by
# Discover itself the first time it tries one (#4557).
SPECIAL_DISTRICTS_TABLE = "bronze.bronze_jurisdictions_special_districts_scraped"
SCRAPED_TABLES = (COUNTIES_TABLE, MUNICIPALITIES_TABLE, TOWNSHIPS_TABLE, SCHOOL_DISTRICTS_TABLE)
# Tables whose row Discover inserts when a stamp finds none. School districts are here because 2,742 of them had no
# row, so their stamps were dropped and every run read them again (#4735). Counties and municipalities share the same
# geoid PK and jurisdiction_id trigger (migration 061), so missing rows there are inserted too (#5447).
_INSERT_ON_STAMP = (
    COUNTIES_TABLE,
    MUNICIPALITIES_TABLE,
    TOWNSHIPS_TABLE,
    SCHOOL_DISTRICTS_TABLE,
    SPECIAL_DISTRICTS_TABLE,
)
# The unique key an inserted row conflicts on: migration-009 tables are keyed on geoid alone (#4735, #5447).
_CONFLICT_KEYS = {
    COUNTIES_TABLE: "geoid",
    MUNICIPALITIES_TABLE: "geoid",
    SCHOOL_DISTRICTS_TABLE: "geoid",
}
_DEFAULT_CONFLICT_KEY = "usps, geoid"
_ENSURED_TABLES = (TOWNSHIPS_TABLE, SCHOOL_DISTRICTS_TABLE, SPECIAL_DISTRICTS_TABLE)
SPECIAL_DISTRICT_ID_PREFIX = "special_district_"
ENTITY_TABLES = {
    "counties": COUNTIES_TABLE,
    "county": COUNTIES_TABLE,
    "cities": MUNICIPALITIES_TABLE,
    "city": MUNICIPALITIES_TABLE,
    "municipalities": MUNICIPALITIES_TABLE,
    "municipality": MUNICIPALITIES_TABLE,
    "townships": TOWNSHIPS_TABLE,
    "township": TOWNSHIPS_TABLE,
    "town": TOWNSHIPS_TABLE,
    "towns": TOWNSHIPS_TABLE,
    "school_districts": SCHOOL_DISTRICTS_TABLE,
    "school_district": SCHOOL_DISTRICTS_TABLE,
    "special_districts": SPECIAL_DISTRICTS_TABLE,
    "special_district": SPECIAL_DISTRICTS_TABLE,
}

_COLUMN_READY: set[str] = set()
_SITE_COLUMN_READY: set[str] = set()
_TABLES_READY: bool = False


def _table_for_entity(entity: str) -> str:
    key = (entity or "").strip().lower()
    table = ENTITY_TABLES.get(key)
    if table is None:
        raise ValueError(
            f"Unknown discover entity: {entity!r} "
            "(expected 'counties', 'cities'/'municipalities', 'townships', 'school_districts' or 'special_districts')"
        )
    return table


_EXTRA_SCRAPED_COL_DDL: tuple[tuple[str, str], ...] = (
    ("youtube_channel_url", "TEXT"),
    ("youtube_channel_id", "TEXT"),
    ("youtube_channel_selection_method", "TEXT"),
    ("youtube_channel_selection_confidence", "NUMERIC"),
    ("channel_checked_at", "TIMESTAMPTZ"),
    ("site_checked_at", "TIMESTAMPTZ"),
)


_SPECIAL_DISTRICTS_DDL = f"""
    CREATE TABLE IF NOT EXISTS {SPECIAL_DISTRICTS_TABLE} (
        geoid VARCHAR(20) NOT NULL,
        usps VARCHAR(2) NOT NULL,
        discovered_at TIMESTAMPTZ,
        homepage_url TEXT,
        youtube_channel_url TEXT,
        youtube_channel_id TEXT,
        youtube_channel_selection_method TEXT,
        youtube_channel_selection_confidence NUMERIC,
        payload JSONB,
        jurisdiction_id TEXT,
        jurisdiction_type TEXT DEFAULT 'special_district',
        jurisdiction_id_source TEXT DEFAULT 'census_gov_id',
        channel_checked_at TIMESTAMPTZ,
        site_checked_at TIMESTAMPTZ,
        PRIMARY KEY (usps, geoid)
    )
"""


def ensure_scraped_tables(conn: Any) -> None:
    """Ensure the townships and special districts tables exist with YouTube/progress columns (#3072, #534, #4557)."""
    global _TABLES_READY
    if _TABLES_READY:
        return
    from scrapers.youtube.schema_guard import is_base_table, missing_columns, set_local_lock_timeout

    did_ddl = False
    cur = conn.cursor()
    try:
        if not is_base_table(conn, TOWNSHIPS_TABLE):
            set_local_lock_timeout(cur)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS bronze.bronze_jurisdictions_townships_scraped (
                    geoid VARCHAR(20) NOT NULL,
                    usps VARCHAR(2) NOT NULL,
                    discovered_at TIMESTAMPTZ,
                    homepage_url TEXT,
                    homepage_final_url TEXT,
                    gsa_matched_domain TEXT,
                    discovery_source TEXT,
                    status TEXT,
                    completeness_score NUMERIC,
                    youtube_channel_url TEXT,
                    youtube_channel_id TEXT,
                    youtube_channel_selection_method TEXT,
                    youtube_channel_selection_confidence NUMERIC,
                    payload JSONB,
                    jurisdiction_id TEXT,
                    jurisdiction_type TEXT DEFAULT 'township',
                    jurisdiction_id_source TEXT DEFAULT 'township_geoid',
                    channel_checked_at TIMESTAMPTZ,
                    site_checked_at TIMESTAMPTZ,
                    PRIMARY KEY (usps, geoid)
                )
                """
            )
            did_ddl = True
        if not is_base_table(conn, SPECIAL_DISTRICTS_TABLE):
            set_local_lock_timeout(cur)
            cur.execute(_SPECIAL_DISTRICTS_DDL)
            did_ddl = True
        col_names = [name for name, _ in _EXTRA_SCRAPED_COL_DDL]
        ddl_by_name = dict(_EXTRA_SCRAPED_COL_DDL)
        for tbl in (SCHOOL_DISTRICTS_TABLE, TOWNSHIPS_TABLE, SPECIAL_DISTRICTS_TABLE):
            if not is_base_table(conn, tbl):
                continue
            schema_name, table_name = tbl.split(".", 1)
            for col_name in missing_columns(conn, schema_name, table_name, col_names):
                set_local_lock_timeout(cur)
                cur.execute(f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS {col_name} {ddl_by_name[col_name]}")
                did_ddl = True
        if did_ddl:
            conn.commit()
        _TABLES_READY = True
    finally:
        cur.close()


_CORE_SCRAPED_TABLES = (COUNTIES_TABLE, MUNICIPALITIES_TABLE)


def ensure_channel_checked_column(conn: Any) -> None:
    """Add ``channel_checked_at`` to whichever core scraped table lacks it (once per process)."""
    if _COLUMN_READY.issuperset(_CORE_SCRAPED_TABLES):
        return
    from scrapers.youtube.schema_guard import set_local_lock_timeout

    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT table_schema || '.' || table_name
            FROM information_schema.columns
            WHERE table_schema = 'bronze'
              AND table_name IN ('bronze_jurisdictions_counties_scraped',
                                 'bronze_jurisdictions_municipalities_scraped')
              AND column_name = 'channel_checked_at'
            """
        )
        have = {str(r[0]) for r in cur.fetchall()}
        for table in _CORE_SCRAPED_TABLES:
            if table not in have:
                set_local_lock_timeout(cur)
                cur.execute(
                    f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS channel_checked_at TIMESTAMPTZ"
                )
        conn.commit()
        _COLUMN_READY.update(_CORE_SCRAPED_TABLES)
    finally:
        cur.close()


def ensure_site_checked_column(conn: Any) -> None:
    """Add ``site_checked_at`` to whichever core scraped table lacks it (once per process, #3693)."""
    if _SITE_COLUMN_READY.issuperset(_CORE_SCRAPED_TABLES):
        return
    from scrapers.youtube.schema_guard import set_local_lock_timeout

    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT table_schema || '.' || table_name
            FROM information_schema.columns
            WHERE table_schema = 'bronze'
              AND table_name IN ('bronze_jurisdictions_counties_scraped',
                                 'bronze_jurisdictions_municipalities_scraped')
              AND column_name = 'site_checked_at'
            """
        )
        have = {str(r[0]) for r in cur.fetchall()}
        for table in _CORE_SCRAPED_TABLES:
            if table not in have:
                set_local_lock_timeout(cur)
                cur.execute(
                    f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS site_checked_at TIMESTAMPTZ"
                )
        conn.commit()
        _SITE_COLUMN_READY.update(_CORE_SCRAPED_TABLES)
    finally:
        cur.close()


def stamp_site_checked(
    conn: Any, *, state_code: str, geoid: str, entity: str = "counties"
) -> bool:
    """Stamp the website check only. ``channel_checked_at`` stays unset until the search is done (#3693)."""
    table = _table_for_entity(entity)
    st, gid = (state_code or "").strip().upper(), (geoid or "").strip()
    if not st or not gid:
        return False
    try:
        if table in _ENSURED_TABLES:
            ensure_scraped_tables(conn)
        else:
            ensure_site_checked_column(conn)
        cur = conn.cursor()
        try:
            cur.execute(
                f"""
                UPDATE {table}
                SET site_checked_at = NOW()
                WHERE usps = %s AND geoid = %s
                """,
                (st, gid),
            )
            updated = cur.rowcount > 0
            if not updated and table in _INSERT_ON_STAMP:
                jid = _jurisdiction_id_for(table, gid)
                # jurisdiction_id is named only when there is one: a migration-built school-district table
                # generates it, and a generated column takes no value, not even NULL (#4735).
                id_col, id_val = (", jurisdiction_id", ", %s") if jid is not None else ("", "")
                cur.execute(
                    f"""
                    INSERT INTO {table} (usps, geoid, site_checked_at{id_col})
                    VALUES (%s, %s, NOW(){id_val})
                    ON CONFLICT ({_conflict_key(table)}) DO UPDATE SET site_checked_at = NOW()
                    """,
                    (st, gid, jid) if jid is not None else (st, gid),
                )
                updated = True
        finally:
            cur.close()
        conn.commit()
        return updated
    except Exception as exc:  # noqa: BLE001 - progress bookkeeping never stops a run
        _rollback(conn)
        logger.warning(
            "site_checked_at not stamped entity={} state={} geoid={}: {}",
            entity,
            st,
            gid,
            exc,
        )
        return False


def stamp_channel_checked(
    conn: Any, *, state_code: str, geoid: str, entity: str = "counties"
) -> bool:
    """Stamp the scraped row for ``entity`` (counties, cities/municipalities, townships, school_districts); True when written."""
    table = _table_for_entity(entity)
    st, gid = (state_code or "").strip().upper(), (geoid or "").strip()
    if not st or not gid:
        return False
    try:
        if table in _ENSURED_TABLES:
            ensure_scraped_tables(conn)
        else:
            ensure_channel_checked_column(conn)
        cur = conn.cursor()
        try:
            cur.execute(
                f"""
                UPDATE {table}
                SET channel_checked_at = NOW()
                WHERE usps = %s AND geoid = %s
                """,
                (st, gid),
            )
            updated = cur.rowcount > 0
            if not updated and table in _INSERT_ON_STAMP:
                jid = _jurisdiction_id_for(table, gid)
                # jurisdiction_id is named only when there is one: a migration-built school-district table
                # generates it, and a generated column takes no value, not even NULL (#4735).
                id_col, id_val = (", jurisdiction_id", ", %s") if jid is not None else ("", "")
                cur.execute(
                    f"""
                    INSERT INTO {table} (usps, geoid, channel_checked_at{id_col})
                    VALUES (%s, %s, NOW(){id_val})
                    ON CONFLICT ({_conflict_key(table)}) DO UPDATE SET channel_checked_at = NOW()
                    """,
                    (st, gid, jid) if jid is not None else (st, gid),
                )
                updated = True
        finally:
            cur.close()
        conn.commit()
        return updated
    except Exception as exc:  # noqa: BLE001 - progress bookkeeping never stops a run
        _rollback(conn)
        logger.warning(
            "channel_checked_at not stamped entity={} state={} geoid={}: {}",
            entity,
            st,
            gid,
            exc,
        )
        return False


def _conflict_key(table: str) -> str:
    """The columns of ``table``'s unique key, for an insert's ON CONFLICT (#4735)."""
    return _CONFLICT_KEYS.get(table, _DEFAULT_CONFLICT_KEY)


def _jurisdiction_id_for(table: str, geoid: str) -> str | None:
    """The jurisdiction_id an inserted progress row carries: only special districts store it (#4557)."""
    return f"{SPECIAL_DISTRICT_ID_PREFIX}{geoid}" if table == SPECIAL_DISTRICTS_TABLE else None


def stamp_channel_checked_for_jurisdiction(conn: Any, jurisdiction_id: str) -> int:
    """Stamp the jurisdiction's scraped row in any scraped table (matched through int_jurisdictions).

    A special district is not in int_jurisdictions, so its row is matched on its geoid (#4557).
    """
    jid = (jurisdiction_id or "").strip()
    if not jid:
        return 0
    if jid.startswith(SPECIAL_DISTRICT_ID_PREFIX):
        geoid = jid[len(SPECIAL_DISTRICT_ID_PREFIX):]
        return _stamp_special_district(conn, jid, geoid)
    try:
        ensure_channel_checked_column(conn)
        updated = 0
        cur = conn.cursor()
        try:
            for table in SCRAPED_TABLES:
                optional = table not in _CORE_SCRAPED_TABLES
                if optional:
                    cur.execute("SAVEPOINT sp_stamp_optional")
                try:
                    cur.execute(
                        f"""
                        UPDATE {table} s
                        SET channel_checked_at = NOW()
                        FROM intermediate.int_jurisdictions j
                        WHERE j.jurisdiction_id = %s
                          AND s.geoid = j.geoid
                          AND s.usps = j.state_code
                        """,
                        (jid,),
                    )
                    updated += max(int(cur.rowcount or 0), 0)
                    if optional:
                        cur.execute("RELEASE SAVEPOINT sp_stamp_optional")
                except Exception:
                    if not optional:
                        raise
                    cur.execute("ROLLBACK TO SAVEPOINT sp_stamp_optional")
                    cur.execute("RELEASE SAVEPOINT sp_stamp_optional")
        finally:
            cur.close()
        conn.commit()
        return updated
    except Exception as exc:  # noqa: BLE001 - progress bookkeeping never stops a run
        _rollback(conn)
        logger.warning("channel_checked_at not stamped jurisdiction={}: {}", jid, exc)
        return 0


def _stamp_special_district(conn: Any, jurisdiction_id: str, geoid: str) -> int:
    """Stamp a special district's progress row by its geoid (census_gov_id), whatever its state (#4557)."""
    try:
        ensure_scraped_tables(conn)
        cur = conn.cursor()
        try:
            cur.execute(
                f"UPDATE {SPECIAL_DISTRICTS_TABLE} SET channel_checked_at = NOW(),"
                " jurisdiction_id = COALESCE(jurisdiction_id, %s) WHERE geoid = %s",
                (jurisdiction_id, geoid),
            )
            updated = max(int(cur.rowcount or 0), 0)
        finally:
            cur.close()
        conn.commit()
        return updated
    except Exception as exc:  # noqa: BLE001 - progress bookkeeping never stops a run
        _rollback(conn)
        logger.warning("channel_checked_at not stamped jurisdiction={}: {}", jurisdiction_id, exc)
        return 0


def _rollback(conn: Any) -> None:
    try:
        conn.rollback()
    except Exception:  # noqa: BLE001 - the connection may already be gone
        pass
