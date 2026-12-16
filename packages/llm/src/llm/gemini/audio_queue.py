"""The Pass 1 batch queue: which meetings go next, in the plan's order, up to this month's Gemini limit (#3121).

``audio_batch submit`` (#3098) sends a meeting list as one batch job. This module decides the list:

1. **Order** (``web_docs/docs/development/diarization-rollout.md``, "Order"):
   Alabama first, then town meetings, councils and county commissions, planning and zoning boards, other boards and
   committees, and school boards last (D12). Within a step, the newest meeting goes first.
2. **Limit:** what is left of this month's Gemini budget, the smaller of the model's monthly limit and the monthly total
   left (``llm.usage.budget``, #3031), read from the usage logs. Each meeting is priced at its worst case at the batch
   rate (``audio_extract.slice_worst_usd``, the same rule ``submit``'s cap uses).
3. **Stop:** the queue stops at the first meeting that doesn't fit. It doesn't skip ahead to a cheaper meeting lower
   down, because that would let lower-priority meetings jump the order.

Input: a JSON list of candidate meetings,
``{"video_id", "place", "state", "date", "minutes", "body_kind"?, "body"?, "source"?, "meeting_id"?, "diarization_route"?}``.
``body_kind`` is one of :data:`BODY_KINDS`; when it is missing it is read from ``body`` (the body's name) by keyword.

Output: the queue as JSONL, one ``{source, video_id, meeting_id, diarization_route, priority, worst_usd, place, state,
date, minutes}`` per line, and optionally the same meetings as the JSON list ``submit --meetings`` reads.

    python -m llm.gemini.audio_queue --candidates candidates.json --out queue.jsonl --submit-file meetings.json
    python -m llm.gemini.audio_queue --candidates candidates.json --out queue.jsonl --remaining-usd 10

Building the queue costs nothing and sends nothing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.gemini import audio_extract as ae
from llm.usage import budget
from llm.usage.calls import usage_log_dir
from llm.usage.prices import load_prices

#: Body kinds in the plan's order after Alabama (diarization-rollout.md, "Order"; D12).
BODY_KINDS = ("town_meeting", "council_commission", "planning_zoning", "other", "school_board")
#: Read a body's kind from its name when ``body_kind`` isn't given. First match wins, so school boards and planning
#: boards are named before the general "board"/"commission" words.
_KIND_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("school_board", re.compile(r"\b(school|education|schools|isd|usd)\b", re.IGNORECASE)),
    ("town_meeting", re.compile(r"\btown meeting\b", re.IGNORECASE)),
    ("planning_zoning", re.compile(r"\b(planning|zoning|land use|board of adjustment)\b", re.IGNORECASE)),
    (
        "council_commission",
        re.compile(
            r"\b(council|commission|commissioners|board of supervisors|select ?board|selectmen|aldermen|"
            r"county board|quorum court|fiscal court|police jury)\b",
            re.IGNORECASE,
        ),
    ),
)
FIRST_STATE = "AL"  # Alabama, every route, first (rollout step 1)
DEFAULT_SOURCE = "youtube"
DEFAULT_ROUTE = "youtube_url"


def body_kind(meeting: dict[str, Any]) -> str:
    """The meeting's body kind: ``body_kind`` when valid, else read from ``body``, else ``other``."""
    given = str(meeting.get("body_kind") or "").strip().lower()
    if given in BODY_KINDS:
        return given
    name = str(meeting.get("body") or "")
    for kind, pattern in _KIND_PATTERNS:
        if pattern.search(name):
            return kind
    return "other"


def priority_step(meeting: dict[str, Any]) -> int:
    """1 for Alabama; 2..6 for the body kinds in :data:`BODY_KINDS` order."""
    if str(meeting.get("state") or "").strip().upper() == FIRST_STATE:
        return 1
    return 2 + BODY_KINDS.index(body_kind(meeting))


def _date_key(meeting: dict[str, Any]) -> str:
    return str(meeting.get("date") or "")[:10]


def order(meetings: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The plan's order: by step, then newest first, then video id (so the order is stable)."""
    items = list(meetings)
    # Newest first within a step: sort by video id, then by date descending (a stable sort keeps the id order on ties).
    items.sort(key=lambda m: str(m.get("video_id") or ""))
    items.sort(key=_date_key, reverse=True)
    items.sort(key=priority_step)
    return items


def meeting_worst_usd(minutes: float, slice_len: int, mode: str = "batch") -> float:
    """The most Pass 1 of one meeting can cost: every slice's worst case (``slice_worst_usd``) at ``mode``'s rate."""
    seconds = int(float(minutes) * 60)
    max_out = ae.slice_max_output_tokens(slice_len)
    return sum(
        ae.slice_worst_usd(min(start + slice_len, seconds) - start, max_out, mode)
        for start in range(0, seconds, slice_len)
    )


def remaining_gemini_usd(
    model: str = ae.MODEL,
    *,
    rows: Iterable[dict[str, Any]] | None = None,
    prices: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> float:
    """What this month's budget leaves for ``model``: the smaller of its own monthly limit left and the monthly total
    left (``llm.usage.budget``), never below 0. A model with no limit of its own is held by the total."""
    now = now or datetime.now(UTC)
    prices = prices if prices is not None else load_prices()
    if rows is None:
        rows = budget.month_rows(usage_log_dir(), now)
    lines = budget.month_to_date(rows, prices, now=now)
    total = next(ln for ln in lines if ln["model"] == "total")
    left = float(total["limit_usd"] or 0.0) - float(total["spent_usd"])
    key = budget.model_key(model)
    line = next((ln for ln in lines if ln["model"] == key), None)
    limit = budget.model_monthly_limit(model)
    if limit is not None:
        spent = float(line["spent_usd"]) if line else 0.0
        left = min(left, limit - spent)
    return max(0.0, round(left, 4))


def _dedupe(meetings: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for m in meetings:
        vid = str(m.get("video_id") or "").strip()
        if not vid or vid in seen:
            continue
        seen.add(vid)
        out.append(m)
    return out


def build_queue(
    candidates: Sequence[dict[str, Any]],
    remaining_usd: float,
    slice_len: int = 1800,
    mode: str = "batch",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """``(queue, left_out)``. The queue is in the plan's order and its worst cases add up to at most ``remaining_usd``.

    A candidate with no length (``minutes``) can't be priced and is left out with that reason. The first meeting that
    doesn't fit stops the queue; it and everything after it are left out."""
    queue: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    committed = 0.0
    stopped = False
    for m in order(_dedupe(candidates)):
        vid = str(m["video_id"]).strip()
        try:
            minutes = float(m.get("minutes"))
        except (TypeError, ValueError):
            minutes = 0.0
        if minutes <= 0:
            left.append({"video_id": vid, "reason": "no length: can't price its worst case"})
            continue
        if stopped:
            left.append({"video_id": vid, "reason": "after the month's limit was reached"})
            continue
        worst = meeting_worst_usd(minutes, slice_len, mode)
        if committed + worst > remaining_usd:
            stopped = True
            left.append(
                {
                    "video_id": vid,
                    "reason": f"worst case ${worst:.4f} would pass the ${remaining_usd:.2f} left this month "
                    f"(${committed:.4f} already queued)",
                }
            )
            continue
        committed += worst
        queue.append(
            {
                "source": str(m.get("source") or DEFAULT_SOURCE),
                "video_id": vid,
                "meeting_id": m.get("meeting_id"),
                "diarization_route": str(m.get("diarization_route") or DEFAULT_ROUTE),
                "priority": priority_step(m),
                "worst_usd": round(worst, 4),
                "place": m.get("place"),
                "state": m.get("state"),
                "date": _date_key(m) or None,
                "minutes": minutes,
            }
        )
    return queue, left


def submit_meetings(queue: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The queue as the JSON list ``audio_batch submit --meetings`` reads."""
    return [
        {k: q[k] for k in ("video_id", "place", "state", "date", "minutes")}
        for q in queue
        if q.get("diarization_route") == DEFAULT_ROUTE
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Pass 1 batch queue under this month's Gemini limit (#3121)")
    parser.add_argument("--candidates", required=True, type=Path, help="JSON list of candidate meetings")
    parser.add_argument("--out", required=True, type=Path, help="Queue file to write (JSONL)")
    parser.add_argument("--submit-file", type=Path, help="Also write the youtube_url meetings for `submit --meetings`")
    parser.add_argument("--slice-minutes", type=float, default=30.0)
    parser.add_argument(
        "--remaining-usd",
        type=float,
        default=None,
        help="Use this instead of what the usage logs leave of this month's Gemini limit (a lower cap for a trial)",
    )
    args = parser.parse_args(argv)
    candidates = json.loads(args.candidates.read_text(encoding="utf-8"))
    if not isinstance(candidates, list):
        logger.error("--candidates must hold a JSON list")
        return 2
    left_this_month = remaining_gemini_usd()
    remaining = left_this_month if args.remaining_usd is None else min(args.remaining_usd, left_this_month)
    queue, left = build_queue(candidates, remaining, int(args.slice_minutes * 60))
    args.out.write_text("".join(json.dumps(q) + "\n" for q in queue), encoding="utf-8")
    if args.submit_file:
        args.submit_file.write_text(json.dumps(submit_meetings(queue), indent=1), encoding="utf-8")
    summary = {
        "remaining_usd": remaining,
        "queued": len(queue),
        "queued_worst_usd": round(sum(q["worst_usd"] for q in queue), 4),
        "left_out": len(left),
        "first_left_out": left[0] if left else None,
    }
    print(json.dumps(summary, indent=1))
    if not queue:
        logger.warning("Nothing queued: ${:.2f} left of this month's Gemini limit", remaining)
    return 0


if __name__ == "__main__":
    sys.exit(main())
