"""Tables and upserts for the news bronze layer (#1672).

``bronze.bronze_news_item`` holds one row per source and URL, whatever the topic. Passages stay
empty here. Links and the GDELT file log sit beside it. Connection helper is the one
``community_events`` uses.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from typing import Any

from ingestion.data_centers.community_events import _dsn

ITEM_TABLE = "bronze.bronze_news_item"
PASSAGE_TABLE = "bronze.bronze_news_item_passage"
LINK_TABLE = "bronze.bronze_news_item_link"
FILE_TABLE = "bronze.bronze_news_gdelt_file"

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {ITEM_TABLE} (
        news_item_id   text        PRIMARY KEY,
        source         text        NOT NULL,
        media_type     text,
        outlet_key     text,
        url            text        NOT NULL,
        title          text,
        publisher      text,
        published_at   timestamptz,
        snippet        text,
        language       text,
        audio_url      text,
        transcript_url text,
        raw            jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL DEFAULT now(),
        last_seen_at   timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS ix_bronze_news_item_published ON {ITEM_TABLE} (published_at DESC);
    CREATE TABLE IF NOT EXISTS {PASSAGE_TABLE} (
        news_item_passage_id text    PRIMARY KEY,
        news_item_id         text    NOT NULL,
        passage_index        int     NOT NULL,
        passage              text    NOT NULL,
        start_seconds        numeric,
        passage_source       text
    );
    CREATE TABLE IF NOT EXISTS {LINK_TABLE} (
        news_item_link_id text PRIMARY KEY,
        news_item_id      text NOT NULL,
        url               text NOT NULL,
        host              text,
        link_kind         text NOT NULL,
        anchor_text       text,
        video_id          text
    );
    CREATE INDEX IF NOT EXISTS ix_bronze_news_item_link_item ON {LINK_TABLE} (news_item_id);
    CREATE TABLE IF NOT EXISTS {FILE_TABLE} (
        file_name    text        PRIMARY KEY,
        rows_seen    int         NOT NULL,
        rows_kept    int         NOT NULL,
        processed_at timestamptz NOT NULL DEFAULT now()
    );
"""

ITEM_COLUMNS = ("news_item_id", "source", "media_type", "outlet_key", "url", "title", "publisher",
                "published_at", "snippet", "language", "audio_url", "transcript_url", "raw")

UPSERT_ITEM_SQL = f"""
    INSERT INTO {ITEM_TABLE} ({", ".join(ITEM_COLUMNS)})
    VALUES %s
    ON CONFLICT (news_item_id) DO UPDATE SET
        last_seen_at = now(),
        title        = COALESCE(EXCLUDED.title, {ITEM_TABLE}.title),
        snippet      = COALESCE(EXCLUDED.snippet, {ITEM_TABLE}.snippet),
        published_at = COALESCE({ITEM_TABLE}.published_at, EXCLUDED.published_at),
        raw          = EXCLUDED.raw
"""

LINK_COLUMNS = ("news_item_link_id", "news_item_id", "url", "host", "link_kind", "anchor_text", "video_id")

UPSERT_LINK_SQL = f"""
    INSERT INTO {LINK_TABLE} ({", ".join(LINK_COLUMNS)})
    VALUES %s
    ON CONFLICT (news_item_link_id) DO UPDATE SET
        link_kind = EXCLUDED.link_kind,
        video_id  = EXCLUDED.video_id
"""

UPSERT_FILE_SQL = f"""
    INSERT INTO {FILE_TABLE} (file_name, rows_seen, rows_kept)
    VALUES (%s, %s, %s)
    ON CONFLICT (file_name) DO UPDATE SET
        rows_seen = EXCLUDED.rows_seen, rows_kept = EXCLUDED.rows_kept, processed_at = now()
"""


def news_item_id(source: str, url: str) -> str:
    """md5 of ``source|url`` (same rule as ``community_events.news_item_id``)."""
    return hashlib.md5(f"{source}|{url}".encode()).hexdigest()


def news_item_link_id(item_id: str, url: str) -> str:
    return hashlib.md5(f"{item_id}|{url}".encode()).hexdigest()


def connect(dsn: str | None = None) -> Any:
    """A psycopg2 connection to the local warehouse (or ``dsn``)."""
    import psycopg2

    return psycopg2.connect(_dsn(dsn))


def create_tables(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()


def processed_files(conn: Any) -> set[str]:
    """The file names already landed. Empty when the file log does not exist yet; nothing is created."""
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s)", (FILE_TABLE,))
        if cur.fetchone()[0] is None:
            return set()
        cur.execute(f"SELECT file_name FROM {FILE_TABLE}")
        return {r[0] for r in cur.fetchall()}


def upsert_items(conn: Any, rows: Sequence[Sequence[Any]]) -> int:
    """Upsert item rows ordered as ``ITEM_COLUMNS`` (``raw`` already a ``Json``)."""
    if not rows:
        return 0
    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        execute_values(cur, UPSERT_ITEM_SQL, list(rows))
    return len(rows)


def upsert_links(conn: Any, rows: Iterable[Sequence[Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        execute_values(cur, UPSERT_LINK_SQL, rows)
    return len(rows)


def record_file(conn: Any, file_name: str, rows_seen: int, rows_kept: int) -> None:
    with conn.cursor() as cur:
        cur.execute(UPSERT_FILE_SQL, (file_name, rows_seen, rows_kept))
