"""Turn a ``*.diarized.json`` result into ``bronze.bronze_meeting_diarization`` rows (#2970).

Pure functions plus a small CLI. The CLI only reads local JSON files and, with ``--apply``, upserts rows; it
never runs a GPU job or touches Azure. Transcript text is not kept: bronze holds turns (who, when), keyed to
the audio by ``(source, source_id)``.

Usage: ``python -m llm.gpu.diarization_bronze --source youtube --source-id <id> --run-id <run> file.diarized.json``
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from loguru import logger

TABLE = "bronze.bronze_meeting_diarization"
COLUMNS = ("source", "source_id", "turn_index", "start_seconds", "end_seconds", "speaker_label",
           "model", "model_version", "run_id")


def turns_from_result(result: dict, source: str, source_id: str, *, model: str | None = None,
                      model_version: str | None = None, run_id: str | None = None) -> list[tuple]:
    """Rows for one result: segments with a speaker and a valid time range, in time order, numbered from 0."""
    segs = []
    for s in (result or {}).get("segments") or []:
        speaker, start, end = s.get("speaker"), s.get("start"), s.get("end")
        if not speaker or start is None or end is None:
            continue
        start, end = float(start), float(end)
        if end < start:
            continue
        segs.append((start, end, str(speaker)))
    segs.sort(key=lambda t: (t[0], t[1]))
    return [(source, source_id, i, a, b, sp, model, model_version, run_id) for i, (a, b, sp) in enumerate(segs)]


def upsert_sql() -> str:
    cols = ", ".join(COLUMNS)
    ph = ", ".join(["%s"] * len(COLUMNS))
    return (f"INSERT INTO {TABLE} ({cols}) VALUES ({ph}) ON CONFLICT (source, source_id, turn_index) DO UPDATE SET "
            "start_seconds = EXCLUDED.start_seconds, end_seconds = EXCLUDED.end_seconds, "
            "speaker_label = EXCLUDED.speaker_label, model = EXCLUDED.model, "
            "model_version = EXCLUDED.model_version, run_id = EXCLUDED.run_id")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load speaker turns from a diarized JSON into bronze (#2970).")
    p.add_argument("path", type=Path)
    p.add_argument("--source", required=True)
    p.add_argument("--source-id", required=True)
    p.add_argument("--model")
    p.add_argument("--model-version")
    p.add_argument("--run-id")
    p.add_argument("--apply", action="store_true", help="write to the database (default: count only)")
    a = p.parse_args(argv)
    rows = turns_from_result(json.loads(a.path.read_text()), a.source, a.source_id, model=a.model,
                             model_version=a.model_version, run_id=a.run_id)
    logger.info("{}: {} speaker turns", a.path.name, len(rows))
    if not a.apply:
        return 0
    import psycopg2  # local import: the pure functions need no driver

    with psycopg2.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.executemany(upsert_sql(), rows)
    logger.success("Upserted {:,} turns into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
