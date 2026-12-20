"""Guard bronze.bronze_events_analysis_ai.id sequence against reusing mart IDs (#4841).

Append-only gold.event_* marts key child rows on ``<bronze_events_analysis_ai.id>_<item_id>``
(``extraction_key``) and ``event_meeting.event_meeting_id``. After a bronze drop/reload the
serial sequence can restart below IDs that those append-only marts still hold, causing new
analyses for different meetings to collide on ``extraction_key`` and ``event_<entity>_id``.

Call ``ensure_analysis_id_sequence_above_event_marts(conn)`` once before inserting into
``bronze.bronze_events_analysis_ai``. It never lowers the sequence and never modifies or
deletes any row.
"""

from __future__ import annotations

from typing import Optional

from loguru import logger
from psycopg2 import sql

TARGET_TABLE = "bronze.bronze_events_analysis_ai"
TARGET_COLUMN = "id"
INT4_MAX = 2_147_483_647

# (table_name, max_id_sql_expression)
_REFERENCING_MARTS: tuple[tuple[str, str], ...] = (
    (TARGET_TABLE, "MAX(id)::bigint"),
    ("gold.event_meeting", "MAX(event_meeting_id)::bigint"),
    (
        "gold.event_decision",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
    (
        "gold.event_financial_item",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
    (
        "gold.event_bill",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
    (
        "gold.event_person",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
    (
        "gold.event_place",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
    (
        "gold.event_topic",
        "MAX(GREATEST(analysis_id::bigint, "
        "CASE WHEN split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$' "
        "THEN split_part(extraction_key, '_', 1)::bigint END))",
    ),
)

_LOCK_KEY = "bronze.bronze_events_analysis_ai_id_seq"


def max_referenced_analysis_id(conn) -> tuple[int, Optional[str]]:
    """Return ``(max_id, table_name)`` across bronze and existing append-only event_* marts."""
    highest = 0
    highest_table: Optional[str] = None
    with conn.cursor() as cur:
        for table_name, expr in _REFERENCING_MARTS:
            cur.execute("SELECT to_regclass(%s) IS NOT NULL", (table_name,))
            exists_row = cur.fetchone()
            if not exists_row or not exists_row[0]:
                continue
            schema, rel = table_name.split(".", 1)
            query = sql.SQL("SELECT COALESCE({}, 0) FROM {}.{}").format(
                sql.SQL(expr),
                sql.Identifier(schema),
                sql.Identifier(rel),
            )
            cur.execute(query)
            row = cur.fetchone()
            val = int(row[0] or 0) if row else 0
            if val > highest:
                highest = val
                highest_table = table_name
    return highest, highest_table


def ensure_analysis_id_sequence_above_event_marts(conn) -> Optional[int]:
    """Raise ``bronze_events_analysis_ai``'s id sequence above all referenced mart IDs.

    Returns the new ``last_value`` if the sequence was raised, or ``None`` if it was
    already safely above every referenced ID (or if no serial sequence exists).
    """
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (_LOCK_KEY,))
        cur.execute(
            """
            SELECT n.nspname, c.relname, format('%%I.%%I', n.nspname, c.relname)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.oid = pg_get_serial_sequence(%s, %s)::regclass
            """,
            (TARGET_TABLE, TARGET_COLUMN),
        )
        seq_row = cur.fetchone()
        if not seq_row:
            logger.warning(
                "No serial sequence found for {}.{}; skipping analysis id floor check",
                TARGET_TABLE,
                TARGET_COLUMN,
            )
            conn.commit()
            return None
        seq_schema, seq_rel, seq_qualified = seq_row

    max_id, source_table = max_referenced_analysis_id(conn)
    if max_id <= 0:
        conn.commit()
        return None
    if max_id >= INT4_MAX:
        conn.rollback()
        raise RuntimeError(
            f"Cannot advance {seq_qualified} above {max_id:,} (from {source_table}): "
            f"{TARGET_TABLE}.{TARGET_COLUMN} is integer (max {INT4_MAX:,})."
        )

    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT last_value, is_called FROM {}.{}").format(
                sql.Identifier(seq_schema),
                sql.Identifier(seq_rel),
            )
        )
        last_value, is_called = cur.fetchone()
        needs_bump = (last_value < max_id) or (not is_called and last_value <= max_id)
        if not needs_bump:
            conn.commit()
            return None
        cur.execute("SELECT setval(%s::regclass, %s, true)", (seq_qualified, max_id))
    conn.commit()
    logger.warning(
        "Raised {} from {} (is_called={}) to {} (highest referenced in {}); "
        "next inserted analysis id will be {}",
        seq_qualified,
        last_value,
        is_called,
        max_id,
        source_table,
        max_id + 1,
    )
    return max_id
