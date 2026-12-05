"""One-time cleanup: remove served meetings of gated (junk / non-government) YouTube channels (#1771).

Why this exists
---------------
The junk-channel gate (``int_youtube_gated_channel`` / ``int_youtube_gated_video``) now keeps new
flagged videos out of ``event_meeting``. ``event_meeting`` is incremental and append-only, and the
marts that read it keep rows that are no longer selected, so the rows already served stay until they
are removed. A full refresh is not the tool here: the bronze inputs of those marts are lossy after
the November 30 bronze drop (``bronze-rebuild-plan-2026-11-30``), so a refresh could shrink them.
This command removes only the rows of the flagged videos, by key, and touches nothing else.

What it removes (all in schema ``gold``; ``bronze`` is never touched, the raw analysis stays)
  1. decision-keyed tables (any table with ``event_decision_id``) for decisions of the flagged meetings;
  2. meeting-keyed tables: every foreign key onto ``gold.event_meeting`` (read from ``pg_constraint``)
     plus every other table with an ``event_meeting_id`` column (``meeting_document`` and others that
     declare no key); partitioned children are reached through their parent;
  3. video-keyed tables: every other base table with a ``video_id`` column;
  4. ``gold.event_meeting`` last (its children must be gone first).

The rule for "flagged" is the same as ``int_youtube_gated_channel``: ``is_junk IS TRUE`` or
``is_government IS FALSE`` in ``bronze.bronze_youtube_channel_classification``. Unclassified
channels are not flagged.

Usage (from the repository root, with the environment loaded)::

    python -m ingestion.youtube.purge_gated_meetings            # dry run: SELECTs only
    python -m ingestion.youtube.purge_gated_meetings --apply    # one transaction; take a backup first

The target is the local warehouse (``NEON_DATABASE_URL_DEV``, else ``localhost:5433``). It refuses a
non-local URL unless ``--target-url-env NAME`` names another environment variable. The URL is never
printed.
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

from loguru import logger

SCHEMA = "gold"
PARENT_TABLE = "event_meeting"
PARENT_KEY = "event_meeting_id"
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
DEFAULT_URL_ENV = "NEON_DATABASE_URL_DEV"

# The rule, written as SQL, independent of the dbt views (which may not be built yet).
# Mirrors models/intermediate/int_youtube_gated_channel.sql.
GATED_CHANNEL_SQL = (
    "SELECT DISTINCT NULLIF(TRIM(channel_id), '') AS channel_id "
    "FROM bronze.bronze_youtube_channel_classification "
    "WHERE NULLIF(TRIM(channel_id), '') IS NOT NULL "
    "AND (is_junk IS TRUE OR is_government IS FALSE)"
)
GATED_VIDEO_SQL = (
    "SELECT b.video_id FROM bronze.bronze_event_youtube b "
    f"JOIN ({GATED_CHANNEL_SQL}) g ON g.channel_id = NULLIF(TRIM(b.channel_id), '') "
    "WHERE b.video_id IS NOT NULL AND b.video_id <> ''"
)
GATED_MEETING_SQL = (
    f"SELECT {PARENT_KEY} FROM {SCHEMA}.{PARENT_TABLE} WHERE video_id IN ({GATED_VIDEO_SQL})"
)
GATED_DECISION_SQL = (
    f"SELECT event_decision_id FROM {SCHEMA}.event_decision WHERE analysis_id IN ({GATED_MEETING_SQL})"
)

# Stage order: children before the parent.
STAGE_DECISION, STAGE_MEETING, STAGE_VIDEO, STAGE_PARENT = 1, 2, 3, 4
_STAGE_LABEL = {
    STAGE_DECISION: "decision-keyed",
    STAGE_MEETING: "meeting-keyed",
    STAGE_VIDEO: "video-keyed",
    STAGE_PARENT: "parent",
}


@dataclass(frozen=True)
class Target:
    """One table and the column that ties its rows to a flagged video."""

    table: str
    column: str
    stage: int

    def _subquery(self) -> str:
        if self.stage == STAGE_DECISION:
            return GATED_DECISION_SQL
        if self.column == "video_id":
            return GATED_VIDEO_SQL
        return GATED_MEETING_SQL

    def where(self) -> str:
        return f"{self.column} IN ({self._subquery()})"

    def count_sql(self) -> str:
        return f"SELECT count(*) FROM {SCHEMA}.{self.table} WHERE {self.where()}"

    def delete_sql(self) -> str:
        return f"DELETE FROM {SCHEMA}.{self.table} WHERE {self.where()}"


def is_local_url(url: str) -> bool:
    """True when the URL's host is the local machine."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname
    except ValueError:
        return False
    # libpq lets ?host= or ?hostaddr= override the host part, so a URL that carries either is not trusted as local.
    if "host=" in (parsed.query or "") or "hostaddr=" in (parsed.query or ""):
        return False
    return (host or "").lower() in LOCAL_HOSTS


def resolve_target_url(environ: dict[str, str], target_url_env: str | None) -> str:
    """Pick the warehouse URL; refuse a non-local one unless its env var was named explicitly."""
    if target_url_env:
        url = (environ.get(target_url_env) or "").strip()
        if not url:
            raise SystemExit(f"--target-url-env {target_url_env}: that variable is empty or unset")
        return url
    url = (
        (environ.get(DEFAULT_URL_ENV) or "").strip()
        or (environ.get("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    )
    if not url:
        raise SystemExit(
            f"Refusing to run: set {DEFAULT_URL_ENV} or OPEN_NAVIGATOR_DATABASE_URL to point at the local warehouse."
        )
    if not is_local_url(url):
        raise SystemExit(
            f"Refusing to run: {DEFAULT_URL_ENV} does not point at the local warehouse. "
            "Name another variable with --target-url-env to run elsewhere on purpose."
        )
    return url


def order_targets(targets: list[Target]) -> list[Target]:
    """Children before the parent: decision-keyed, meeting-keyed, video-keyed, then event_meeting."""
    seen: set[tuple[str, str]] = set()
    out: list[Target] = []
    for t in sorted(targets, key=lambda x: (x.stage, x.table, x.column)):
        key = (t.table, t.column)
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out


def build_targets(
    *,
    fk_children: list[tuple[str, str]],
    meeting_key_tables: list[str],
    decision_key_tables: list[str],
    video_key_tables: list[str],
    skip: frozenset[str] = frozenset(),
) -> list[Target]:
    """Turn the catalog findings into the ordered list of deletes.

    ``fk_children`` are (table, column) pairs with a declared foreign key onto event_meeting.
    """
    targets: list[Target] = [Target(PARENT_TABLE, "video_id", STAGE_PARENT)]
    for table, column in fk_children:
        targets.append(Target(table, column, STAGE_MEETING))
    for table in meeting_key_tables:
        targets.append(Target(table, PARENT_KEY, STAGE_MEETING))
    for table in decision_key_tables:
        targets.append(Target(table, "event_decision_id", STAGE_DECISION))
    for table in video_key_tables:
        targets.append(Target(table, "video_id", STAGE_VIDEO))
    kept = [t for t in targets if t.table not in skip or t.stage == STAGE_PARENT]
    # event_decision is both decision parent and meeting child: keep only its meeting-keyed delete
    kept = [t for t in kept if not (t.table == "event_decision" and t.stage == STAGE_DECISION)]
    # a table already purged by meeting id does not need a second video_id pass
    return order_targets(kept)


# --- catalog discovery (SELECT only) ------------------------------------------------------------

_BASE = "k.relkind IN ('r','p') AND NOT k.relispartition"

_FK_SQL = f"""
SELECT k.relname, a.attname
FROM pg_constraint c
JOIN pg_class k ON k.oid = c.conrelid
JOIN pg_namespace n ON n.oid = k.relnamespace AND n.nspname = '{SCHEMA}'
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
WHERE c.contype = 'f' AND c.confrelid = '{SCHEMA}.{PARENT_TABLE}'::regclass
  AND array_length(c.conkey, 1) = 1 AND {_BASE}
ORDER BY 1, 2
"""

_COLUMN_SQL = f"""
SELECT k.relname
FROM information_schema.columns c
JOIN pg_class k ON k.relname = c.table_name
JOIN pg_namespace n ON n.oid = k.relnamespace AND n.nspname = c.table_schema
WHERE c.table_schema = '{SCHEMA}' AND c.column_name = %s AND {_BASE}
ORDER BY 1
"""


def discover(cur, skip: frozenset[str]) -> list[Target]:
    cur.execute(_FK_SQL)
    fk = [(r[0], r[1]) for r in cur.fetchall()]
    names: dict[str, list[str]] = {}
    for column in (PARENT_KEY, "event_decision_id", "video_id"):
        cur.execute(_COLUMN_SQL, (column,))
        names[column] = [r[0] for r in cur.fetchall()]
    fk_tables = {t for t, _ in fk}
    return build_targets(
        fk_children=fk,
        meeting_key_tables=[t for t in names[PARENT_KEY] if t not in fk_tables and t != PARENT_TABLE],
        decision_key_tables=names["event_decision_id"],
        video_key_tables=[t for t in names["video_id"] if t != PARENT_TABLE],
        skip=skip,
    )


def gated_channels(cur) -> tuple[int, list[tuple[str, str, int, int]]]:
    """(count of gated channels, [(channel_id, reason, videos in bronze, meetings in event_meeting)])
    for the gated channels that have at least one served meeting."""
    cur.execute(f"SELECT count(*) FROM ({GATED_CHANNEL_SQL}) x")
    total = cur.fetchone()[0]
    cur.execute(
        f"""
        SELECT g.channel_id,
               coalesce(max(cl.flag_reason), ''),
               count(DISTINCT b.video_id),
               count(DISTINCT m.{PARENT_KEY})
        FROM ({GATED_CHANNEL_SQL}) g
        JOIN bronze.bronze_event_youtube b ON NULLIF(TRIM(b.channel_id), '') = g.channel_id
        LEFT JOIN bronze.bronze_youtube_channel_classification cl ON cl.channel_id = g.channel_id
        LEFT JOIN {SCHEMA}.{PARENT_TABLE} m ON m.video_id = b.video_id
        GROUP BY g.channel_id
        HAVING count(DISTINCT m.{PARENT_KEY}) > 0
        ORDER BY 4 DESC, 1
        """
    )
    return total, [(r[0], r[1], r[2], r[3]) for r in cur.fetchall()]


# --- child tables (#1771, found on the first --apply) -------------------------------------------------

_CHILD_FK_SQL = f"""
SELECT ck.relname, ca.attname, pa.attname
FROM pg_constraint c
JOIN pg_class ck ON ck.oid = c.conrelid
JOIN pg_namespace cn ON cn.oid = ck.relnamespace AND cn.nspname = '{SCHEMA}'
JOIN pg_class pk ON pk.oid = c.confrelid
JOIN pg_namespace pn ON pn.oid = pk.relnamespace AND pn.nspname = '{SCHEMA}'
JOIN pg_attribute ca ON ca.attrelid = c.conrelid AND ca.attnum = c.conkey[1]
JOIN pg_attribute pa ON pa.attrelid = c.confrelid AND pa.attnum = c.confkey[1]
WHERE c.contype = 'f' AND pk.relname = %s AND array_length(c.conkey, 1) = 1
  AND ck.relkind IN ('r','p') AND NOT ck.relispartition
ORDER BY 1, 2
"""


def child_rows_sql(child: str, child_col: str, parent: str, parent_col: str, parent_where: str) -> str:
    """The rows of a child table that point at the parent rows about to go (a FK the target list does not cover)."""
    return f"{child_col} IN (SELECT {parent_col} FROM {SCHEMA}.{parent} WHERE {parent_where})"


def child_targets(cur, table: str, where: str, depth: int = 0, seen: frozenset[str] = frozenset()) -> list[tuple[str, str]]:
    """(child table, WHERE) pairs, deepest first, for every table with a foreign key onto ``table``'s rows in ``where``.

    The first --apply stopped on data_center_comment_place, which points at data_center_comment: a table the target
    list removes by video, but whose own children it did not know. event_meeting's children are already targets."""
    if depth > 3 or table == PARENT_TABLE:
        return []
    cur.execute(_CHILD_FK_SQL, (table,))
    out: list[tuple[str, str]] = []
    for child, child_col, parent_col in cur.fetchall():
        if child in seen or child == table:
            continue
        child_where = child_rows_sql(child, child_col, table, parent_col, where)
        out.extend(child_targets(cur, child, child_where, depth + 1, seen | {table}))
        out.append((child, child_where))
    return out


# --- run ----------------------------------------------------------------------------------------


def run(url: str, *, apply: bool, skip: frozenset[str]) -> dict[str, int]:
    import psycopg2

    conn = psycopg2.connect(url)
    try:
        # One snapshot for the whole run (#1771 review): every statement sees the same verdicts, so a verdict written by a
        # crawl mid-run cannot make one stage remove children of a meeting another stage keeps.
        conn.set_session(isolation_level='REPEATABLE READ', readonly=not apply, autocommit=False)
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout = '600s'")
            targets = discover(cur, skip)
            total, channels = gated_channels(cur)
            logger.info("{} channel(s) are gated; {} have served meetings:", total, len(channels))
            for channel_id, reason, n_videos, n_meetings in channels:
                logger.info("  {}  videos={}  meetings={}  {}", channel_id, n_videos, n_meetings, reason)

            counts: dict[str, int] = {}
            verb = "removing" if apply else "would remove"
            for t in targets:
                # Rows in other tables that point at this one's rows go first.
                for child, child_where in child_targets(cur, t.table, t.where()):
                    if apply:
                        cur.execute(f"DELETE FROM {SCHEMA}.{child} WHERE {child_where}")
                        n = cur.rowcount
                    else:
                        cur.execute(f"SELECT count(*) FROM {SCHEMA}.{child} WHERE {child_where}")
                        n = cur.fetchone()[0]
                    counts[f"{child}<-{t.table}"] = counts.get(f"{child}<-{t.table}", 0) + n
                    if n:
                        logger.info("{} {:>6} row(s) {} [child of {}]", verb, n, f"from {SCHEMA}.{child}", t.table)
                if apply:
                    cur.execute(t.delete_sql())
                    n = cur.rowcount
                else:
                    cur.execute(t.count_sql())
                    n = cur.fetchone()[0]
                counts[f"{t.table}.{t.column}"] = n
                if n:
                    logger.info("{} {:>6} row(s) {} [{}] ({})", verb, n, f"from {SCHEMA}.{t.table}",
                                _STAGE_LABEL[t.stage], t.column)
            total_rows = sum(counts.values())
            if apply:
                conn.commit()
                logger.success("Committed: removed {:,} row(s) from {} table(s)", total_rows,
                               sum(1 for v in counts.values() if v))
            else:
                conn.rollback()
                logger.success("Dry run: {:,} row(s) in {} table(s) would be removed "
                               "(nothing changed; pass --apply to remove them)", total_rows,
                               sum(1 for v in counts.values() if v))
            return counts
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Remove served meetings of junk / non-government YouTube channels from gold (#1771). "
                    "Dry run unless --apply.",
    )
    p.add_argument("--apply", action="store_true",
                   help="Remove the rows, in ONE transaction. Without it, only SELECTs run.")
    p.add_argument("--target-url-env", default=None, metavar="NAME",
                   help="Name of the env var holding the target URL (needed to run against a non-local database)")
    p.add_argument("--skip-table", action="append", default=[], metavar="TABLE",
                   help="A gold table to leave alone (repeatable)")
    args = p.parse_args(argv)

    url = resolve_target_url(dict(os.environ), args.target_url_env)
    run(url, apply=args.apply, skip=frozenset(args.skip_table))
    return 0


if __name__ == "__main__":
    sys.exit(main())
