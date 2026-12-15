"""Load ``mentions.json`` files into bronze ``bronze.bronze_meeting_mention`` (#3264).

Bronze keeps every mention, private people's names included (AGENTS.md: privacy is applied where data is served, in
the ``meeting_reading_mention`` mart). A rerun upserts onto the key, so it is idempotent.

Usage::

    python -m llm.mentions.load --dry-run
    python -m llm.mentions.load --dir data/cache/gemini_audio
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from loguru import logger

TABLE = "bronze.bronze_meeting_mention"
DEFAULT_DIR = Path("data/cache/gemini_audio")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id       text        NOT NULL,
    transcript_id  text        NOT NULL,
    turn_id        text        NOT NULL,
    start_seconds  integer     NOT NULL,
    mention_kind   text        NOT NULL,
    mention_norm   text        NOT NULL,
    mention_text   text        NOT NULL,
    matched_id     text,
    matched_text   text,
    match_method   text        NOT NULL,
    score          numeric(5, 3),
    extracted_at   timestamptz,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, transcript_id, turn_id, mention_kind, mention_norm)
)
"""
COLS = (
    "video_id",
    "transcript_id",
    "turn_id",
    "start_seconds",
    "mention_kind",
    "mention_norm",
    "mention_text",
    "matched_id",
    "matched_text",
    "match_method",
    "score",
    "extracted_at",
)
KEY = ("video_id", "transcript_id", "turn_id", "mention_kind", "mention_norm")
UPSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(f'%({c})s' for c in COLS)}) "
    f"ON CONFLICT ({', '.join(KEY)}) DO UPDATE SET "
    + ", ".join(f"{c} = excluded.{c}" for c in COLS if c not in KEY)
    + ", loaded_at = now()"
)


def rows_from_file(path: Path) -> list[dict[str, Any]]:
    """The bronze rows of one mentions.json."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    return [
        {
            "video_id": doc["video_id"],
            "transcript_id": doc["transcript_id"],
            "extracted_at": doc.get("extracted_at"),
            **{
                k: m.get(k)
                for k in COLS
                if k not in ("video_id", "transcript_id", "extracted_at")
            },
        }
        for m in doc["mentions"]
    ]


def collect(directory: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*/mentions.json")):
        try:
            rows.extend(rows_from_file(path))
        except (ValueError, KeyError) as exc:
            logger.warning("{}: {}", path, exc)
    return rows


def write(rows: Iterable[dict[str, Any]], url: str, chunk: int = 2000) -> int:
    import psycopg2
    from psycopg2.extras import execute_batch

    rows = list(rows)
    conn = psycopg2.connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            execute_batch(cur, UPSERT, rows, page_size=chunk)
    finally:
        conn.close()
    return len(rows)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load meeting mentions into bronze (#3264)")
    p.add_argument(
        "--dir", default=str(DEFAULT_DIR), help="folder of <video_id>/ cache folders"
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--database-url", default="", help="default: the dev target")
    args = p.parse_args(argv)
    rows = collect(Path(args.dir))
    logger.info(
        "{:,} mentions in {:,} meetings", len(rows), len({r["video_id"] for r in rows})
    )
    if args.dry_run or not rows:
        return 0
    from core_lib.db.target_url import resolve_target_database_url

    n = write(rows, args.database_url or resolve_target_database_url("dev"))
    logger.success("upserted {:,} mentions into {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
