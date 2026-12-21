"""Score newly captioned meetings each night so the free Gemini list keeps refilling (#4931).

Runs the free ``llm.claude.side_vote_score`` scorer (no model call, zero cost) over unread meetings in a target
year that do not yet appear in the existing score JSONL files (for example ``data/cache/overnight_20261214/score/*.jsonl``
and ``data/cache/side_vote_score/*.jsonl``), writing ``data/cache/side_vote_score/<YYYY-MM-DD>.jsonl`` atomically.

    python -m llm.claude.side_vote_score_nightly \\
        --year 2026 \\
        --existing data/cache/overnight_20261214/score/*.jsonl data/cache/side_vote_score/*.jsonl \\
        --out-dir data/cache/side_vote_score

When there are no new (video_id, topic_slug) pairs to score, no file is written and the command exits 0.
"""

from __future__ import annotations

import argparse
import glob
import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.claude import side_vote_score as svs

DEFAULT_YEAR = 2026
DEFAULT_OUT_DIR = "data/cache/side_vote_score"
DEFAULT_EXISTING_GLOBS = (
    "data/cache/overnight_20261214/score/*.jsonl",
    "data/cache/side_vote_score/*.jsonl",
)

STATES_SQL = (
    "SELECT DISTINCT state_code FROM gold.topic_transcript_link "
    "WHERE state_code IS NOT NULL AND topic_id = ANY(%s) "
    "AND extract(year from event_date) = %s "
    "ORDER BY state_code"
)


def expand_globs(patterns: Sequence[str]) -> list[Path]:
    seen: set[Path] = set()
    paths: list[Path] = []
    for pattern in patterns:
        matches = sorted(glob.glob(pattern))
        for raw in matches:
            path = Path(raw)
            if path.is_file() and path not in seen:
                seen.add(path)
                paths.append(path)
    return paths


def load_scored_pairs(paths: Iterable[Path]) -> set[tuple[str, str]]:
    """Return ``{(video_id, topic_slug), ...}`` already present in score JSONL files."""
    scored: set[tuple[str, str]] = set()
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                vid = str(row.get("video_id") or "")
                slug = str(row.get("topic_slug") or "")
                if vid and slug:
                    scored.add((vid, slug))
    return scored


def load_states_with_candidates(
    year: int, database_url: str | None = None
) -> list[str]:
    conn = svs._connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(STATES_SQL, (list(svs.PRIMARY_TOPIC_ID.values()), year))
            return [str(r[0]) for r in cur.fetchall() if r[0]]
    finally:
        conn.close()


def filter_unscored(
    cands: dict[str, Any], already_scored: set[tuple[str, str]]
) -> tuple[dict[tuple[str, str], int], dict[str, Any]]:
    """Keep only ``(video_id, topic_slug)`` pairs not yet in ``already_scored``."""
    pairs = {key: yr for key, yr in cands["pairs"].items() if key not in already_scored}
    needed_vids = {vid for vid, _ in pairs}
    meetings = {
        vid: meta for vid, meta in cands["meetings"].items() if vid in needed_vids
    }
    return pairs, meetings


def score_new_meetings(
    *,
    year: int,
    states: Sequence[str],
    already_scored: set[tuple[str, str]],
    weights: dict[str, float],
    database_url: str | None = None,
) -> list[dict[str, Any]]:
    phrases = svs.load_phrases(database_url)
    all_rows: list[dict[str, Any]] = []
    for state in states:
        cands = svs.load_candidates(state, (year, year), database_url)
        pairs, meetings = filter_unscored(cands, already_scored)
        if not pairs:
            continue
        texts = svs.load_texts(sorted(meetings), database_url)
        agenda = svs.load_agenda_hits(meetings, phrases, database_url)
        rows = svs.score_pairs(texts, pairs, phrases, agenda, weights)
        for row in rows:
            row["year"] = str(pairs[(row["video_id"], row["topic_slug"])])
            row["state_code"] = state
        already_scored.update(pairs.keys())
        all_rows.extend(rows)
        logger.info(
            "{}: scored {} new (meeting, topic) rows across {} meetings",
            state,
            len(rows),
            len(meetings),
        )
    all_rows.sort(key=lambda r: -float(r.get("score") or 0.0))
    return all_rows


def write_jsonl_atomic(out: Path, rows: Sequence[dict[str, Any]]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.name}.tmp")
    tmp.write_text(
        "".join(json.dumps(r) + "\n" for r in rows),
        encoding="utf-8",
    )
    tmp.replace(out)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.side_vote_score_nightly",
        description="Free nightly scorer: score newly captioned meetings for free_daily_list (#4931).",
    )
    ap.add_argument("--year", type=int, default=DEFAULT_YEAR)
    ap.add_argument(
        "--states",
        nargs="+",
        default=None,
        help="2-letter state codes to check (default: all states with Tier 1 candidates in --year)",
    )
    ap.add_argument(
        "--existing",
        nargs="*",
        default=list(DEFAULT_EXISTING_GLOBS),
        help="glob patterns for existing score JSONL files to skip already-scored pairs",
    )
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    ap.add_argument(
        "--date",
        default=None,
        help="output filename stem YYYY-MM-DD (default: today UTC)",
    )
    ap.add_argument(
        "--weights", default=None, help="optional weights.json from calibrate"
    )
    ap.add_argument("--database-url", default=None)
    ap.add_argument("--dry-run", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    existing_paths = expand_globs(ns.existing)
    already_scored = load_scored_pairs(existing_paths)
    logger.info(
        "Loaded {:,} already-scored (video_id, topic_slug) pairs from {} file(s)",
        len(already_scored),
        len(existing_paths),
    )

    states = (
        [s.upper() for s in ns.states]
        if ns.states
        else load_states_with_candidates(ns.year, ns.database_url)
    )
    weights = (
        json.loads(Path(ns.weights).read_text(encoding="utf-8"))
        if ns.weights
        else svs.WEIGHTS
    )
    rows = score_new_meetings(
        year=ns.year,
        states=states,
        already_scored=already_scored,
        weights=weights,
        database_url=ns.database_url,
    )
    if not rows:
        logger.info("No new unscored meetings for {}; nothing written.", ns.year)
        return 0

    day = ns.date or datetime.now(UTC).strftime("%Y-%m-%d")
    out = Path(ns.out_dir) / f"{day}.jsonl"
    if ns.dry_run:
        logger.info(
            "Dry run: would write {:,} new rows to {}",
            len(rows),
            out,
        )
        return 0

    write_jsonl_atomic(out, rows)
    logger.success("Wrote {:,} new score rows to {}", len(rows), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
