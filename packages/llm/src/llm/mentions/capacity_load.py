"""Load ``capacity.json`` files into bronze ``bronze.bronze_meeting_speaker_capacity`` (#3390).

``llm.mentions.capacity`` writes one ``capacity.json`` per meeting folder: what each public speaker says they are, in
their own first-person words, with the evidence turn and the rule that matched (no verbatim words). This loader lands
those rows in bronze unchanged; the ``meeting_speaker_capacity`` mart (next slice) picks the latest transcript per
meeting, upgrades a named group to ``nonprofit`` from ``mdm_organization`` and keeps sensitive values out of served
data. A rerun upserts onto the key, so it is idempotent.

Grain: one row per meeting (``video_id``), transcript, speaker label, capacity and named group (``org_key``, the
lower-cased group name, or ``''`` when the capacity names none), at the first turn that states it
(``evidence_turn_id``).

Usage::

    python -m llm.mentions.capacity_load --dry-run
    python -m llm.mentions.capacity_load --dir data/cache/gemini_audio
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from loguru import logger

from llm.mentions.capacity import CAPACITIES, DEFAULT_DIR

TABLE = "bronze.bronze_meeting_speaker_capacity"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id          text        NOT NULL,
    transcript_id     text        NOT NULL,
    speaker_label     text        NOT NULL,
    speaker_capacity  text        NOT NULL,
    org_key           text        NOT NULL DEFAULT '',
    speaker_org_name  text,
    evidence_turn_id  text        NOT NULL,
    start_seconds     integer,
    rule              text        NOT NULL,
    version           text,
    extracted_at      timestamptz,
    loaded_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, transcript_id, speaker_label, speaker_capacity, org_key)
)
"""
COLS = (
    "video_id",
    "transcript_id",
    "speaker_label",
    "speaker_capacity",
    "org_key",
    "speaker_org_name",
    "evidence_turn_id",
    "start_seconds",
    "rule",
    "version",
    "extracted_at",
)
KEY = ("video_id", "transcript_id", "speaker_label", "speaker_capacity", "org_key")
UPSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(f'%({c})s' for c in COLS)}) "
    f"ON CONFLICT ({', '.join(KEY)}) DO UPDATE SET "
    + ", ".join(f"{c} = excluded.{c}" for c in COLS if c not in KEY)
    + ", loaded_at = now()"
)


def org_key(name: str | None) -> str:
    """The key part for a named group: lower-cased, spaces collapsed; ``''`` for none."""
    return " ".join((name or "").split()).lower()


def rows_from_file(path: Path) -> list[dict[str, Any]]:
    """The bronze rows of one capacity.json. A row with an unknown capacity or no speaker is skipped (logged)."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    rows: dict[tuple[str, ...], dict[str, Any]] = {}
    for c in doc["capacities"]:
        cap = c.get("speaker_capacity")
        speaker = (c.get("speaker_label") or "").strip()
        if cap not in CAPACITIES or not speaker or not c.get("evidence_turn_id"):
            logger.warning(
                "{}: skipped a capacity row ({!r}, speaker {!r})", path, cap, speaker
            )
            continue
        org = c.get("speaker_org_name") or None
        row = {
            "video_id": doc["video_id"],
            "transcript_id": doc["transcript_id"],
            "speaker_label": speaker,
            "speaker_capacity": cap,
            "org_key": org_key(org),
            "speaker_org_name": org,
            "evidence_turn_id": str(c["evidence_turn_id"]),
            "start_seconds": int(c["start_seconds"])
            if c.get("start_seconds") is not None
            else None,
            "rule": c.get("rule") or "",
            "version": doc.get("version"),
            "extracted_at": doc.get("extracted_at"),
        }
        key = tuple(row[k] for k in KEY)
        rows.setdefault(key, row)  # the file lists the first turn first; keep it
    return list(rows.values())


def collect(directory: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*/capacity.json")):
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
    p = argparse.ArgumentParser(
        description="Load public speakers' stated capacities into bronze (#3390)"
    )
    p.add_argument(
        "--dir", default=str(DEFAULT_DIR), help="folder of <video_id>/ cache folders"
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--database-url", default="", help="default: the dev target")
    args = p.parse_args(argv)
    rows = collect(Path(args.dir))
    logger.info(
        "{:,} speaker capacities in {:,} meetings",
        len(rows),
        len({r["video_id"] for r in rows}),
    )
    if args.dry_run or not rows:
        return 0
    from core_lib.db.target_url import resolve_target_database_url

    n = write(rows, args.database_url or resolve_target_database_url("dev"))
    logger.success("upserted {:,} speaker capacities into {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
