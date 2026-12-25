"""Bronze tables and writes for pasted Google News results (#3199). Creates tables only; never drops or deletes.

``bronze.bronze_news_paste`` keeps every paste whole (who, when, the query, the raw text). ``bronze_news_paste_story``
keeps one row per story the person chose to save, keyed ``paste_story_id`` = md5(topic | publisher | headline), so the
same story pasted again is a duplicate, not a second row. dbt reads both (``stg_news_paste_story`` -> ``news_story``).
The dbt on-run-start macro ``ensure_news_paste_tables`` creates the same tables; keep the two in step.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

import psycopg2
from loguru import logger

from ingestion.news.paste import Place

PASTE_TABLE = "bronze.bronze_news_paste"
STORY_TABLE = "bronze.bronze_news_paste_story"

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {PASTE_TABLE} (
    paste_id    bigserial   PRIMARY KEY,
    pasted_at   timestamptz NOT NULL DEFAULT now(),
    pasted_by   text,
    topic_slug  text        NOT NULL,
    state_code  text        NOT NULL,
    query       text,
    raw_text    text        NOT NULL
);
CREATE TABLE IF NOT EXISTS {STORY_TABLE} (
    paste_story_id     text        PRIMARY KEY,
    paste_id           bigint      NOT NULL REFERENCES {PASTE_TABLE} (paste_id),
    position           int         NOT NULL,
    topic_slug         text        NOT NULL,
    state_code         text        NOT NULL,
    publisher          text,
    title              text        NOT NULL,
    snippet            text,
    age_text           text,
    story_at           timestamptz,
    story_at_precision text,
    jurisdiction_id    text,
    place_match        text,
    place_field        text,
    url                text        NOT NULL,
    url_kind           text        NOT NULL DEFAULT 'search',
    saved_at           timestamptz NOT NULL DEFAULT now()
);
"""

PLACES_SQL = """
SELECT jurisdiction_id, name, jurisdiction_type
FROM public.jurisdictions
WHERE state_code = %s
  AND is_government
  AND jurisdiction_type IN ('county', 'city', 'town')
  AND nullif(trim(name), '') IS NOT NULL
"""


@dataclass(frozen=True)
class StoryRow:
    paste_story_id: str
    position: int
    publisher: str | None
    title: str
    snippet: str | None
    age_text: str | None
    story_at: datetime | None
    story_at_precision: str | None
    jurisdiction_id: str | None
    place_match: str | None
    place_field: str | None
    url: str
    url_kind: str = "search"


@contextmanager
def connect(dsn: str | None = None):
    conn = psycopg2.connect(dsn or os.environ["OPEN_NAVIGATOR_DATABASE_URL"])
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_tables(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()
    from core_lib.db import lock_safe

    lock_safe.ensure_index(
        conn, STORY_TABLE, "ix_bronze_news_paste_story_topic_state", "(topic_slug, state_code)"
    )


def state_places(conn, state_code: str) -> list[Place]:
    """The state's government counties, cities and towns from ``public.jurisdictions`` (the governed layer)."""
    with conn.cursor() as cur:
        cur.execute(PLACES_SQL, (state_code.upper(),))
        return [Place(r[0], r[1], r[2]) for r in cur.fetchall()]


def held_ids(conn, topic_slug: str) -> set[str]:
    """paste_story_ids already saved for the topic; empty when no paste has been saved yet (the table may not exist)."""
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s)", (STORY_TABLE,))
        if cur.fetchone()[0] is None:
            return set()
        cur.execute(
            f"SELECT paste_story_id FROM {STORY_TABLE} WHERE topic_slug = %s",
            (topic_slug,),
        )
        return {r[0] for r in cur.fetchall()}


def save_paste(
    conn,
    *,
    pasted_by: str | None,
    topic_slug: str,
    state_code: str,
    query: str | None,
    raw_text: str,
    stories: Iterable[StoryRow],
) -> tuple[int, int, int]:
    """Store the paste and its chosen stories. Returns (paste_id, saved, duplicates): a story already held under the
    same topic, publisher and headline is a duplicate and is left as it was."""
    with conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO {PASTE_TABLE} (pasted_by, topic_slug, state_code, query, raw_text) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING paste_id",
            (pasted_by, topic_slug, state_code, query, raw_text),
        )
        paste_id = cur.fetchone()[0]
        saved = duplicates = 0
        seen: set[str] = set()
        for s in stories:
            if s.paste_story_id in seen:
                duplicates += 1
                continue
            seen.add(s.paste_story_id)
            cur.execute(
                f"""
                INSERT INTO {STORY_TABLE} (
                    paste_story_id, paste_id, position, topic_slug, state_code, publisher, title, snippet, age_text,
                    story_at, story_at_precision, jurisdiction_id, place_match, place_field, url, url_kind
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (paste_story_id) DO NOTHING
                """,
                (
                    s.paste_story_id,
                    paste_id,
                    s.position,
                    topic_slug,
                    state_code,
                    s.publisher,
                    s.title,
                    s.snippet,
                    s.age_text,
                    s.story_at,
                    s.story_at_precision,
                    s.jurisdiction_id,
                    s.place_match,
                    s.place_field,
                    s.url,
                    s.url_kind,
                ),
            )
            if cur.rowcount == 1:
                saved += 1
            else:
                duplicates += 1
    logger.info(
        "news paste {} ({} {}): {} saved, {} duplicates",
        paste_id,
        topic_slug,
        state_code,
        saved,
        duplicates,
    )
    return paste_id, saved, duplicates
