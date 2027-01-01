"""Load the Pass 2 meeting reads and their transcript turns into bronze (#3076, plan #3040 section 7).

``python -m llm.gemini.audio_extract analyze`` writes ``data/cache/gemini_audio/<video_id>/pass2-v<n>-<stamp>-report.json``
next to the Pass 1 transcript it read. dbt can't read files, so this copies each report whole, and the transcript's
turns, into two bronze tables:

- ``bronze.bronze_meeting_pass2``: one row per (video_id, prompt_version, run_at). ``report`` is the JSON as written.
- ``bronze.bronze_meeting_pass2_turn``: one row per (video_id, transcript_id, turn_id). Turn ids are the ones Pass 2
  numbered (T1, T2 ... in time order, ``meeting_pass2.number_turns``), so a side's ``turn_id`` joins straight to its turn.

Nothing is computed here beyond that numbering. Names stay whole in bronze (AGENTS.md: privacy applies where data is
served); the JSON extraction, the privacy filter and the place join are in dbt (``stg_meeting_pass2*``).

Only reports whose checks passed are loaded unless ``--include-failed`` is given. A rerun is idempotent: the same
report upserts onto its key.

``--pass1-unread`` (#3973) also loads the turns of meetings that have a finished Pass 1 transcript but no Pass 2 report
loaded yet, so the free daily Gemini pass reaches the speaker-labelled transcript count without a paid Claude read. It
takes the transcript Pass 2 would read (the newest ``transcribe-*-snapped.txt``, ``audio_extract._latest_transcript``)
and numbers its turns the same way, so a later read upserts onto the same rows. Nothing unread is served: the marts
(``meeting_reading_turn`` and the rest) join turns only to a meeting's latest passed read.

Usage::

    python -m llm.claude.load_pass2 --dry-run
    python -m llm.claude.load_pass2 --dir data/cache/gemini_audio
    python -m llm.claude.load_pass2 --pass1-unread      # also unread Pass 1 transcripts' turns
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
#: The caption-timed Pass 1 transcript that Pass 2 reads (the newest one per meeting).
PASS1_GLOB = "transcribe-*-snapped.txt"
_STAMP = re.compile(r"-(\d{8}T\d{6}Z)(?:-[A-Za-z0-9]+)?-report\.json$")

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
"""
TURN_NEW_COLUMNS = {"speaker_meeting_label": "text"}  # added lock-safe (#2345)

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
    non_key = [c for c in cols if c not in key]
    sets = ", ".join(f"{c} = excluded.{c}" for c in non_key)
    # Only rewrite rows whose values actually changed (#5452): otherwise nightly reruns of
    # load_pass2 --pass1-unread overwrite loaded_at on every historical meeting on disk.
    changed = " OR ".join(f"target.{c} IS DISTINCT FROM excluded.{c}" for c in non_key)
    where = f" WHERE {changed}" if changed else ""
    return (
        f"INSERT INTO {table} AS target ({', '.join(cols)}) VALUES ({', '.join(f'%({c})s' for c in cols)}) "
        f"ON CONFLICT ({', '.join(key)}) DO UPDATE SET {sets}, loaded_at = now(){where}"
    )


REPORT_UPSERT = _upsert(
    REPORT_TABLE, REPORT_COLS, ("video_id", "prompt_version", "run_at")
)
TURN_UPSERT = _upsert(TURN_TABLE, TURN_COLS, ("video_id", "transcript_id", "turn_id"))


def run_at_from_name(path: Path) -> datetime:
    """The run time the analyze step put in the file name (e.g. ``pass2-v1-20261210T235106Z-report.json`` or batch-collected ``pass2-v5-20270101T221453Z-231896240da-report.json``)."""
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


def meeting_labels(transcript_text: str) -> dict[str, str]:
    """Slice label → meeting-wide label for one transcript (#3396), by names heard and roles, never voice.

    Worked out from the transcript's own text, not read from ``<stem>.speakers.json``: Pass 2 reads the caption-timed
    copy (``<stem>-snapped.txt``) while that file sits beside the original, and older transcripts have none.
    """
    from llm.gemini.speaker_stitch import stitch_lines

    return stitch_lines(transcript_text.splitlines())


def turn_rows(video_id: str, transcript_file: Path) -> list[dict[str, Any]]:
    """The turns of one stored transcript, numbered exactly as Pass 2 numbered them."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns

    text = transcript_file.read_text(encoding="utf-8")
    turns = number_turns(parse_turns(text))
    labels = meeting_labels(text)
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


def pass1_transcript(video_dir: Path) -> Path | None:
    """The transcript Pass 2 would read for this meeting: the newest ``transcribe-*-snapped.txt``, else none."""
    files = sorted(video_dir.glob(PASS1_GLOB))
    return files[-1] if files else None


def collect_unread(
    directory: Path, read_videos: Iterable[str]
) -> tuple[list[dict[str, Any]], int, list[str]]:
    """Turn rows of meetings with a finished Pass 1 transcript and no loaded read, how many meetings they cover, and
    the transcripts that couldn't be read.

    A meeting whose only report failed its checks counts as unread unless ``--include-failed`` loaded that report.
    """
    skip = set(read_videos)
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    meetings = 0
    if not directory.is_dir():
        return rows, meetings, problems
    for video_dir in sorted(p for p in directory.iterdir() if p.is_dir()):
        video_id = video_dir.name
        if video_id in skip:
            continue
        tfile = pass1_transcript(video_dir)
        if tfile is None:
            continue
        try:
            got = turn_rows(video_id, tfile)
        except (ValueError, OSError) as exc:
            problems.append(f"{video_id}/{tfile.name}: {exc}")
            continue
        if got:
            rows.extend(got)
            meetings += 1
    return rows, meetings, problems


def snap_waiting(video_dir: Path) -> bool:
    """Line a finished Pass 1 transcript up with its captions when nothing has yet, so it can be loaded.

    The daily audio pass writes ``transcribe-*.txt`` only; the loader reads ``-snapped`` files. Without this step its
    transcripts never reached the database (all of them after 17 December 2026). Returns whether a file was written; a
    meeting with no captions is left as it is. A low caption match is recorded in ``-compare.json``, as before.
    """
    if not video_dir.is_dir() or pass1_transcript(video_dir) is not None:
        return False
    raw = sorted(video_dir.glob("transcribe-*.txt"))
    if not raw:
        return False
    from llm.gemini import audio_extract as ae

    try:
        ae.run_compare(argparse.Namespace(video_id=video_dir.name, transcript=str(raw[-1])))
    except Exception as exc:  # one meeting must not stop the rest
        logger.warning("{}: not lined up with captions: {}", video_dir.name, type(exc).__name__)
        return False
    return pass1_transcript(video_dir) is not None


def load_meeting(video_dir: Path, url: str = "") -> int:
    """Line up and load one meeting's Pass 1 turns as soon as it is transcribed; returns the turns written."""
    snap_waiting(video_dir)
    tfile = pass1_transcript(video_dir)
    if tfile is None:
        return 0
    rows = turn_rows(video_dir.name, tfile)
    if not rows:
        return 0
    return write([], rows, url or database_url())[1]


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
    from core_lib.db.lock_safe import ensure_columns
    from psycopg2.extras import execute_batch

    reports, turns = list(reports), list(turns)
    conn = psycopg2.connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
        ensure_columns(conn, TURN_TABLE, TURN_NEW_COLUMNS)
        with conn, conn.cursor() as cur:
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
        "--pass1-unread",
        action="store_true",
        help="also load the turns of finished Pass 1 transcripts with no Pass 2 report loaded (#3973)",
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
    if args.pass1_unread:
        if not args.dry_run and Path(args.dir).is_dir():
            snapped = sum(snap_waiting(d) for d in sorted(Path(args.dir).iterdir()) if d.name not in videos)
            logger.info("{:,} transcripts lined up with their captions", snapped)
        unread, n_unread, unread_problems = collect_unread(Path(args.dir), videos)
        for msg in unread_problems:
            logger.warning("{}", msg)
        problems = problems + unread_problems
        turns = turns + unread
        logger.info("{:,} turns from {:,} unread Pass 1 transcripts", len(unread), n_unread)
    if args.dry_run or not (reports or turns):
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
