"""Load the side-reason tags into bronze (#3566).

``python -m llm.claude.side_reasons`` writes one checked tag per JSON line in ``data/cache/side_reasons/*.jsonl``.
dbt can't read files, so this copies each line, tag JSON whole, into ``bronze.bronze_meeting_side_reason`` (one row per
(meeting_reading_side_id, classifier_version, list_version, tagged_at)). Nothing is computed here: the JSON extraction is
``stg_meeting_side_reason`` and the marts are ``meeting_reading_side_reason`` and ``topic_place_reason``.

The table is created even when there is nothing to load, so dbt can build the marts empty. A rerun is idempotent.

Usage::

    python -m llm.claude.load_side_reasons --dry-run
    python -m llm.claude.load_side_reasons --dir data/cache/side_reasons
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from loguru import logger

TABLE = "bronze.bronze_meeting_side_reason"
DEFAULT_DIR = Path("data/cache/side_reasons")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    meeting_reading_side_id text        NOT NULL,
    video_id                text        NOT NULL,
    proposition_slug        text        NOT NULL,
    side                    text        NOT NULL,
    list_version            integer     NOT NULL,
    classifier_version      text        NOT NULL,
    model                   text,
    tagged_at               timestamptz NOT NULL,
    tag                     jsonb       NOT NULL,
    cost_usd                numeric(10, 6),
    source_file             text        NOT NULL,
    loaded_at               timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_reading_side_id, classifier_version, list_version, tagged_at)
)
"""

COLS = (
    "meeting_reading_side_id",
    "video_id",
    "proposition_slug",
    "side",
    "list_version",
    "classifier_version",
    "model",
    "tagged_at",
    "tag",
    "cost_usd",
    "source_file",
)
KEY = ("meeting_reading_side_id", "classifier_version", "list_version", "tagged_at")
UPSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(f'%({c})s' for c in COLS)}) "
    f"ON CONFLICT ({', '.join(KEY)}) DO UPDATE SET "
    + ", ".join(f"{c} = excluded.{c}" for c in COLS if c not in KEY)
    + ", loaded_at = now()"
)

REQUIRED = (
    "meeting_reading_side_id",
    "video_id",
    "proposition_slug",
    "side",
    "list_version",
    "classifier_version",
    "tagged_at",
    "tag",
)


def row_from_line(line: str, source_file: str) -> dict[str, Any]:
    data = json.loads(line)
    missing = [k for k in REQUIRED if data.get(k) in (None, "")]
    if missing:
        raise ValueError(f"missing {', '.join(missing)}")
    if data["side"] not in ("for", "against"):
        raise ValueError(f"side {data['side']!r} is not for or against")
    if not isinstance(data["tag"], dict) or not isinstance(
        data["tag"].get("reasons"), list
    ):
        raise TypeError("tag has no reasons list")
    return {
        **{k: data.get(k) for k in COLS if k not in ("tag", "source_file")},
        "list_version": int(data["list_version"]),
        "tag": json.dumps(data["tag"], ensure_ascii=False),
        "source_file": source_file,
    }


def collect(directory: Path) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for path in sorted(Path(directory).glob("*.jsonl")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rows.append(row_from_line(line, path.name))
            except (ValueError, TypeError) as exc:
                problems.append(f"{path.name}:{n}: {exc}")
    return rows, problems


def write(rows: Iterable[dict[str, Any]], url: str, chunk: int = 2000) -> int:
    import psycopg2
    from psycopg2.extras import execute_batch

    rows = list(rows)
    conn = psycopg2.connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            if rows:
                execute_batch(cur, UPSERT, rows, page_size=chunk)
    finally:
        conn.close()
    return len(rows)


def database_url() -> str:
    """The dev database target (OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV); --database-url overrides."""
    from core_lib.db.target_url import resolve_target_database_url

    return resolve_target_database_url("dev")


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m llm.claude.load_side_reasons",
        description="Load side-reason tags into bronze (#3566)",
    )
    p.add_argument(
        "--dir", default=str(DEFAULT_DIR), help="folder of *.jsonl tag files"
    )
    p.add_argument(
        "--dry-run", action="store_true", help="read and count; write nothing"
    )
    p.add_argument("--database-url", default="", help="default: the dev target")
    args = p.parse_args(argv)
    rows, problems = collect(Path(args.dir))
    for msg in problems:
        logger.warning("{}", msg)
    logger.info(
        "{:,} tags for {:,} sides in {}",
        len(rows),
        len({r["meeting_reading_side_id"] for r in rows}),
        args.dir,
    )
    if args.dry_run:
        logger.info("nothing written (dry run)")
        return 0
    n = write(rows, args.database_url or database_url())
    logger.success("upserted {:,} tags into {}", n, TABLE)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
