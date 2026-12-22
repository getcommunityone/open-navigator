"""The meeting list the daily free-key Gemini pass reads (#3973).

``gemini-free-daily.service`` runs this just before ``llm.gemini.free_daily``, so each night's run starts from a fresh
list. Until 2026-12-20 the list was a file built by hand on 2026-12-15, data-center meetings only, and it would have run
out on about 2026-12-22.

It reads the free side-or-vote scores (``llm.claude.side_vote_score score``, one JSON line per meeting and topic; no
model call) and keeps the unread 2026 YouTube meetings: no Pass 1 transcript under ``data/cache/gemini_audio`` and no
read in ``bronze.bronze_meeting_pass2_turn`` or ``gold.meeting_reading``. Each meeting's place, date and length come
from ``bronze.bronze_event_youtube`` (length from its captions when the video has none). A meeting needs a place and
at least 10 minutes.

Each row carries what ``free_daily.order_meetings`` sorts on: ``data_center`` (the data-centers topic has phrase hits),
``public_comment`` and ``score``. For a data-center meeting those two come from the data-centers topic itself; for any
other meeting, from its best-scoring topic. So data-center meetings go first, those with public comment ahead of the rest, then the highest score.

    python -m llm.gemini.free_daily_list --scores 'data/cache/overnight_20261214/score/*.jsonl' \\
        --out data/cache/gemini_free_daily/meetings.json

Read-only on the warehouse; writes only ``--out``. A run that finds no score file, or keeps no meeting, leaves the old
list in place and exits 1.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from loguru import logger

YEAR = "2026"
MIN_MINUTES = 10
DATA_CENTER_SLUG = "data-centers"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

DONE_SQL = (
    "SELECT DISTINCT video_id FROM bronze.bronze_meeting_pass2_turn "
    "UNION SELECT video_id FROM gold.meeting_reading"
)
MEETING_SQL = """
SELECT DISTINCT ON (e.video_id) e.video_id, e.jurisdiction_name AS place, e.state_code AS state,
       e.event_date AS date, coalesce(e.duration_minutes, cap.minutes) AS minutes, e.title
FROM bronze.bronze_event_youtube e
LEFT JOIN LATERAL (
    SELECT nullif(floor(max((s ->> 'start')::numeric + coalesce((s ->> 'duration')::numeric, 0)) / 60), 0)::int
           AS minutes
    FROM bronze.bronze_event_youtube_transcript t
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE WHEN jsonb_typeof(t.segments) = 'array' THEN t.segments ELSE '[]'::jsonb END) AS s
    WHERE t.video_id = e.video_id AND s ? 'start'
) cap ON e.duration_minutes IS NULL
WHERE e.video_id = ANY(%s) ORDER BY e.video_id"""


def read_scores(paths: Iterable[Path]) -> Iterable[dict[str, Any]]:
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    yield json.loads(line)


def best_by_meeting(
    rows: Iterable[dict[str, Any]], done: set[str]
) -> dict[str, dict[str, Any]]:
    """One entry per unread YouTube meeting of ``YEAR``: its best score, whether that topic had public markers, and
    whether the data-centers topic had any phrase hit."""
    best: dict[str, dict[str, Any]] = {}
    for r in rows:
        vid = str(r.get("video_id") or "")
        if not vid or vid.startswith("openpublica:") or vid in done:
            continue
        if str(r.get("year") or "") != YEAR:
            continue
        cur = best.setdefault(
            vid, {"score": float("-inf"), "public_comment": False, "data_center": False}
        )
        score = float(r.get("score") or 0.0)
        public = (r.get("public_markers") or 0) > 0
        if r.get("topic_slug") == DATA_CENTER_SLUG and (r.get("topic_hits") or 0) > 0:
            # A data-center meeting is ranked on the data-center topic itself: its public speaking and its score, so
            # speakers on another topic can't lift it into the first tier (review of #4930).
            cur.update(data_center=True, score=score, public_comment=public)
        elif not cur["data_center"] and score > cur["score"]:
            cur["score"] = score
            cur["public_comment"] = public
    return best


def build_rows(
    best: dict[str, dict[str, Any]], meetings: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Join the scores to the meetings' place, date and length; drop what can't be placed or timed, or isn't 2026."""
    out = []
    for m in meetings:
        vid = m["video_id"]
        minutes = m.get("minutes")
        date = str(m.get("date") or "")[:10]
        if (
            vid not in best
            or not m.get("place")
            or not minutes
            or minutes < MIN_MINUTES
        ):
            continue
        if not date.startswith(YEAR):
            continue
        b = best[vid]
        out.append(
            {
                "video_id": vid,
                "place": m["place"],
                "state": m.get("state") or "",
                "date": date,
                "minutes": int(minutes),
                "title": m.get("title") or "",
                "score": round(b["score"], 3),
                "data_center": b["data_center"],
                "public_comment": b["public_comment"],
            }
        )
    return out


def transcribed(audio_root: Path) -> set[str]:
    return {
        p.parent.name
        for p in audio_root.glob("*/transcribe-*.txt")
        if p.parent.is_dir()
    }


def expand(patterns: Sequence[str]) -> list[Path]:
    paths: list[Path] = []
    for pattern in patterns:
        paths += [Path(p) for p in sorted(glob.glob(pattern))]
    return paths


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Build the free-key Gemini pass's meeting list from the side-or-vote scores (#3973)"
    )
    p.add_argument(
        "--scores",
        nargs="+",
        required=True,
        help="score JSONL files or glob patterns (llm.claude.side_vote_score score output)",
    )
    p.add_argument("--out", type=Path, required=True, help="the list to write (JSON)")
    p.add_argument("--database-url", default=None)
    args = p.parse_args(argv)

    from llm.claude.side_vote_score import _connect
    from llm.gemini import audio_extract as ae
    from llm.gemini import failures as fail
    from llm.typesafe.screen_transcripts import _database_url

    fail.load_env()
    paths = expand(args.scores)
    if not paths:
        logger.error(
            "No score file matches {}; the list is left as it was", args.scores
        )
        return 1
    url = _database_url(args.database_url or "")
    host = (urlparse(url).hostname or "").lower()
    if host not in LOCAL_HOSTS:
        # The fallback order ends at NEON_DATABASE_URL (prod); this list is built from the local warehouse only.
        logger.error(
            "Refusing a non-local database ({}); the list is left as it was",
            host or "unknown host",
        )
        return 1
    conn = _connect(url)
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(DONE_SQL)
            done = {r[0] for r in cur.fetchall()} | transcribed(ae._audio_root())
            best = best_by_meeting(read_scores(paths), done)
            cur.execute(MEETING_SQL, (list(best),))
            cols = [d[0] for d in cur.description]
            meetings = [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]
    finally:
        conn.close()
    rows = build_rows(best, meetings)
    if not rows:
        logger.error("No unread {} meeting kept; the list is left as it was", YEAR)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    os.replace(tmp, args.out)
    logger.success(
        "{:,} unread {} meetings ({:,} data center, {:,} with public comment, {:,} hours) from {} score files",
        len(rows),
        YEAR,
        sum(r["data_center"] for r in rows),
        sum(r["public_comment"] for r in rows),
        round(sum(r["minutes"] for r in rows) / 60),
        len(paths),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
