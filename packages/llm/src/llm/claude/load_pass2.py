"""Load the Pass 2 meeting reads and their transcript turns into bronze (#3076, plan #3040 section 7).

``python -m llm.gemini.audio_extract analyze`` writes ``data/cache/gemini_audio/<video_id>/pass2-v1-<stamp>-report.json``
next to the Pass 1 transcript it read. dbt can't read files, so this copies each report whole, and the transcript's
turns, into two bronze tables:

- ``bronze.bronze_meeting_pass2``: one row per (video_id, prompt_version, run_at). ``report`` is the JSON as written.
- ``bronze.bronze_meeting_pass2_turn``: one row per (video_id, transcript_id, turn_id). Turn ids are the ones Pass 2
  numbered (T1, T2 ... in time order, ``meeting_pass2.number_turns``), so a side's ``turn_id`` joins straight to its turn.

Nothing is computed here beyond that numbering. Names stay whole in bronze (AGENTS.md: privacy applies where data is
served); the JSON extraction, the privacy filter and the place join are in dbt (``stg_meeting_pass2*``).

Only reports whose checks passed are loaded unless ``--include-failed`` is given. A rerun is idempotent: the same
report upserts onto its key.

Usage::

    python -m llm.claude.load_pass2 --dry-run
    python -m llm.claude.load_pass2 --dir data/cache/gemini_audio
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

REPORT_TABLE = "bronze.bronze_meeting_pass2"
TURN_TABLE = "bronze.bronze_meeting_pass2_turn"
DEFAULT_DIR = Path("data/cache/gemini_audio")
REPORT_GLOB = "*/pass2-*-report.json"
_STAMP = re.compile(r"-(\d{8}T\d{6}Z)-report\.json$")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {REPORT_TABLE} (
    video_id        text        NOT NULL,
    prompt_version  text        NOT NULL,
    run_at          timestamptz NOT NULL,
    report          jsonb       NOT NULL,
    passed          boolean     NOT NULL,
    model           text,
    cost_usd        numeric(10, 5),
    transcript_id   text,
    source_file     text        NOT NULL,
    loaded_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, prompt_version, run_at)
);
CREATE TABLE IF NOT EXISTS {TURN_TABLE} (
    video_id        text        NOT NULL,
    transcript_id   text        NOT NULL,
    turn_id         text        NOT NULL,
    turn_no         integer     NOT NULL,
    speaker_label   text,
    role            text,
    speaker_name    text,
    start_seconds   integer     NOT NULL,
    turn_text       text,
    speaker_meeting_label text,
    loaded_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, transcript_id, turn_id)
);
ALTER TABLE {TURN_TABLE} ADD COLUMN IF NOT EXISTS speaker_meeting_label text
"""

REPORT_COLS = (
    "video_id",
    "prompt_version",
    "run_at",
    "report",
    "passed",
    "model",
    "cost_usd",
    "transcript_id",
    "source_file",
)
TURN_COLS = (
    "video_id",
    "transcript_id",
    "turn_id",
    "turn_no",
    "speaker_label",
    "role",
    "speaker_name",
    "start_seconds",
    "turn_text",
    "speaker_meeting_label",
)


def _upsert(table: str, cols: Sequence[str], key: Sequence[str]) -> str:
    sets = ", ".join(f"{c} = excluded.{c}" for c in cols if c not in key)
    return (
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(f'%({c})s' for c in cols)}) "
        f"ON CONFLICT ({', '.join(key)}) DO UPDATE SET {sets}, loaded_at = now()"
    )


REPORT_UPSERT = _upsert(
    REPORT_TABLE, REPORT_COLS, ("video_id", "prompt_version", "run_at")
)
TURN_UPSERT = _upsert(TURN_TABLE, TURN_COLS, ("video_id", "transcript_id", "turn_id"))


def run_at_from_name(path: Path) -> datetime:
    """The run time the analyze step put in the file name (``pass2-v1-20261210T235106Z-report.json``)."""
    m = _STAMP.search(path.name)
    if not m:
        raise ValueError(f"{path.name}: no run stamp in the file name")
    return datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)


def report_row(path: Path, report: dict[str, Any]) -> dict[str, Any]:
    transcript = report.get("transcript")
    return {
        "video_id": report["video_id"],
        "prompt_version": report["prompt_version"],
        "run_at": run_at_from_name(path),
        "report": json.dumps(report),
        "passed": bool(report.get("passed")),
        "model": report.get("model_used"),
        "cost_usd": report.get("cost_usd"),
        "transcript_id": Path(transcript).stem if transcript else None,
        "source_file": f"{path.parent.name}/{path.name}",
    }


def meeting_labels(transcript_file: Path) -> dict[str, str]:
    """Slice label → meeting-wide label from the transcript's ``<stem>.speakers.json`` (#3396), or {} without one.

    The map is the text-cue stitch's (``llm.gemini.speaker_stitch``): names heard and roles, never voice. An
    unreadable or unexpected file counts as no map, so the turns still load with ``speaker_meeting_label`` null.
    """
    from llm.gemini.speaker_stitch import sidecar_path

    path = sidecar_path(transcript_file)
    if not path.is_file():
        return {}
    try:
        labels = json.loads(path.read_text(encoding="utf-8")).get("labels")
    except (OSError, ValueError, AttributeError) as exc:
        logger.warning("{}: speaker map unreadable ({}); loading without meeting labels", path.name, exc)
        return {}
    if not isinstance(labels, dict):
        return {}
    return {str(k): str(v) for k, v in labels.items() if str(k).strip() and str(v).strip()}


def turn_rows(video_id: str, transcript_file: Path) -> list[dict[str, Any]]:
    """The turns of one stored transcript, numbered exactly as Pass 2 numbered them."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns

    turns = number_turns(parse_turns(transcript_file.read_text(encoding="utf-8")))
    labels = meeting_labels(transcript_file)
    return [
        {
            "video_id": video_id,
            "transcript_id": transcript_file.stem,
            "turn_id": t.turn_id,
            "turn_no": int(t.turn_id[1:]),
            "speaker_label": t.speaker,
            "role": t.role,
            "speaker_name": None if t.name in ("", "-") else t.name,
            "start_seconds": t.t0_sec,
            "turn_text": t.text,
            "speaker_meeting_label": labels.get(t.speaker) if t.speaker else None,
        }
        for t in turns
    ]


def collect(
    directory: Path, include_failed: bool
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Report rows, turn rows and a list of problems (a missing transcript, an unreadable report)."""
    reports: list[dict[str, Any]] = []
    turns: dict[tuple[str, str], list[dict[str, Any]]] = {}
    problems: list[str] = []
    for path in sorted(directory.glob(REPORT_GLOB)):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            row = report_row(path, report)
        except (ValueError, KeyError) as exc:
            problems.append(f"{path}: {exc}")
            continue
        if not row["passed"] and not include_failed:
            continue
        reports.append(row)
        tid = row["transcript_id"]
        if tid and (row["video_id"], tid) not in turns:
            tfile = path.parent / (tid + ".txt")
            if tfile.exists():
                turns[(row["video_id"], tid)] = turn_rows(row["video_id"], tfile)
            else:
                problems.append(f"{path.name}: transcript {tfile.name} not found")
    return reports, [r for rows in turns.values() for r in rows], problems


def database_url() -> str:
    """The dev database target (OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV); --database-url overrides."""
    from core_lib.db.target_url import resolve_target_database_url

    return resolve_target_database_url("dev")


def write(
    reports: Iterable[dict[str, Any]],
    turns: Iterable[dict[str, Any]],
    url: str,
    chunk: int = 2000,
) -> tuple[int, int]:
    import psycopg2
    from psycopg2.extras import execute_batch

    reports, turns = list(reports), list(turns)
    conn = psycopg2.connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            execute_batch(cur, REPORT_UPSERT, reports, page_size=chunk)
            execute_batch(cur, TURN_UPSERT, turns, page_size=chunk)
    finally:
        conn.close()
    return len(reports), len(turns)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Load Pass 2 meeting reads and transcript turns into bronze (#3076)"
    )
    p.add_argument(
        "--dir", default=str(DEFAULT_DIR), help="folder of <video_id>/ cache folders"
    )
    p.add_argument(
        "--include-failed",
        action="store_true",
        help="also load reports whose checks failed",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="read and count; write nothing"
    )
    p.add_argument(
        "--database-url", default="", help="default: the dev target (OPEN_NAVIGATOR_DATABASE_URL / NEON_DATABASE_URL_DEV)"
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    reports, turns, problems = collect(Path(args.dir), args.include_failed)
    for msg in problems:
        logger.warning("{}", msg)
    videos = {r["video_id"] for r in reports}
    logger.info(
        "{:,} reports for {:,} meetings, {:,} turns in {}",
        len(reports),
        len(videos),
        len(turns),
        args.dir,
    )
    if args.dry_run or not reports:
        logger.info("nothing written" + (" (dry run)" if args.dry_run else ""))
        return 0
    n_reports, n_turns = write(reports, turns, args.database_url or database_url())
    logger.success(
        "upserted {:,} reports into {} and {:,} turns into {}",
        n_reports,
        REPORT_TABLE,
        n_turns,
        TURN_TABLE,
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
