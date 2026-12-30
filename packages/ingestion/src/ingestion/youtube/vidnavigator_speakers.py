"""Load VidNavigator's saved "who spoke" answers into bronze, whole (#5706).

One run on 16 and 17 December 2026 asked VidNavigator who spoke in about a thousand government meeting videos, and
saved each answer as ``<youtube id>.json``. This lands one row per video in
``bronze.bronze_vidnavigator_speaker_read``: the answer, its evidence and the video's details as JSONB, unchanged.
Splitting an answer into speakers is dbt's work. It calls nothing on the internet and costs nothing.

The answers name residents as well as officials. Bronze keeps the source whole; whatever serves it shows a private
person as "First L." at most, and no student at all (``AGENTS.md``, "Privacy and data ethics").

Usage:
    python -m ingestion.youtube.vidnavigator_speakers load data/cache/vidnavigator_speakers
    python -m ingestion.youtube.vidnavigator_speakers load data/cache/vidnavigator_speakers --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import psycopg2
from loguru import logger
from psycopg2.extras import Json, execute_values

TABLE = "bronze.bronze_vidnavigator_speaker_read"

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id text PRIMARY KEY,
    result jsonb NOT NULL,
    evidence jsonb,
    video_info jsonb,
    speaker_count integer NOT NULL,
    completed_at timestamptz,
    source_file text NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE {TABLE} IS
    'VidNavigator''s saved answer to "who spoke", one row per YouTube video, as received (#5706). Names residents: '
    'never serve it as it is.';
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (video_id, result, evidence, video_info, speaker_count, completed_at, source_file)
VALUES %s
ON CONFLICT (video_id) DO UPDATE SET
    result = EXCLUDED.result, evidence = EXCLUDED.evidence, video_info = EXCLUDED.video_info,
    speaker_count = EXCLUDED.speaker_count, completed_at = EXCLUDED.completed_at,
    source_file = EXCLUDED.source_file, loaded_at = now()
"""

_ANSWER_FILE = re.compile(r"^([A-Za-z0-9_-]{11})\.json$")


def read_answer(path: Path) -> tuple[Any, ...] | None:
    """One saved answer as a row, or None when the file isn't a finished answer."""
    name = _ANSWER_FILE.match(path.name)
    if not name:
        return None
    try:
        data = (json.loads(path.read_text(encoding="utf-8")) or {}).get("data")
    except (ValueError, AttributeError) as exc:
        logger.warning("{} is not a saved answer: {}", path.name, type(exc).__name__)
        return None
    if not isinstance(data, dict) or data.get("task_status") != "completed" or not isinstance(data.get("result"), dict):
        return None
    result = data["result"]
    speakers = result.get("speakers")
    return (
        name.group(1), Json(result), Json(data.get("evidence")), Json(data.get("video_info")),
        len(speakers) if isinstance(speakers, list) else 0, data.get("completed_at"), path.name,
    )


def answers(folder: Path) -> Iterator[tuple[Any, ...]]:
    for path in sorted(folder.glob("*.json")):
        row = read_answer(path)
        if row:
            yield row


def load(conn: Any, folder: Path) -> int:
    """Upsert every finished answer in the folder. Returns how many."""
    rows = list(answers(folder))
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
        if rows:
            execute_values(cur, UPSERT_SQL, rows, page_size=200)
    conn.commit()
    return len(rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load VidNavigator's saved speaker answers into bronze.")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("load", help="load a folder of <youtube id>.json files")
    one.add_argument("folder", type=Path)
    one.add_argument("--dsn", default=os.environ.get("OPEN_NAVIGATOR_DATABASE_URL", ""))
    one.add_argument("--dry-run", action="store_true", help="count the finished answers and stop")
    args = parser.parse_args(argv)

    if not args.folder.is_dir():
        parser.error(f"no such folder: {args.folder}")
    if args.dry_run:
        rows = list(answers(args.folder))
        logger.info("{:,} finished answers, {:,} with at least one speaker", len(rows), sum(1 for r in rows if r[4]))
        return 0
    if not args.dsn:
        parser.error("set OPEN_NAVIGATOR_DATABASE_URL or pass --dsn")
    conn = psycopg2.connect(args.dsn)
    try:
        logger.success("{:,} answers in {}", load(conn, args.folder), TABLE)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
