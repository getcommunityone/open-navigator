"""The daily Gemini audio pass (Pass 1) on the free keys' quota (#3973).

Free quota resets at midnight Pacific and is lost if unused, so one run a day (00:30 America/Los_Angeles) reads
unread 2026 meetings with one worker per working free key. The pure pieces here are unit-tested with fakes:

* :func:`select_free_keys` - only keys tagged ``free`` (``GEMINI_KEY_TIER_n=free``) and not set aside. An untagged
  key counts as paid (``keys.py``) and is never selected.
* :func:`classify_outcome` - the 402 rule. A 402 (prepayment credits depleted) sets that key aside and the meeting
  goes back to the queue for another free key; it is neither a quota stop nor a meeting failure.
* :class:`WorkerState` - a worker stops on its daily quota or after :data:`MAX_CONSECUTIVE_FAILURES` failures in a row.
* :func:`order_meetings` - data-center meetings first, public-comment wording ahead of the rest of them, then the
  side-or-vote score, highest first.

The run never uses a paid key, never imports Claude, and logs only key names. Each call is billed 0 on a free-tier
key (``failures.billed_usd``).

    python -m llm.gemini.free_daily --dry-run --meetings meetings.json
    python -m llm.gemini.free_daily --meetings meetings.json
"""

from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from llm.gemini import keys as key_state

MAX_CONSECUTIVE_FAILURES = 3
#: Outcomes of one meeting on one key.
OK = "ok"
QUOTA = (
    "quota"  # the key's daily quota is used: the worker stops, the meeting goes back
)
CREDIT = "credit"  # HTTP 402: the key is set aside and named, the meeting goes to another free key
FAILED = "failed"  # the meeting failed: counts toward the worker's three in a row


def select_free_keys(
    refs: Iterable[key_state.KeyRef] | None = None,
    *,
    aside: Iterable[str] | None = None,
) -> list[key_state.KeyRef]:
    """Keys tagged free and not set aside, in number order. Paid and untagged keys are left out."""
    refs = list(key_state.ordered_keys() if refs is None else refs)
    skip = set(key_state.set_aside() if aside is None else aside)
    return [r for r in refs if r.tier == "free" and r.name not in skip]


def classify_outcome(status: int | None, body: str) -> str:
    """What a failed call means: ``credit`` (402, key set aside), ``quota`` (daily, worker stops) or ``failed``."""
    kind = key_state.classify_failure(status, body)
    if kind == key_state.REASON_CREDIT:
        return CREDIT
    if kind == key_state.REASON_DAILY:
        return QUOTA
    return FAILED


@dataclass
class WorkerState:
    """One worker's stop rules. ``record`` returns True while the worker may go on."""

    key: str
    consecutive_failures: int = 0
    stopped_because: str | None = None

    def record(self, outcome: str) -> bool:
        if outcome == OK:
            self.consecutive_failures = 0
        elif outcome == QUOTA:
            self.stopped_because = "daily quota used"
        elif outcome == CREDIT:
            self.stopped_because = "HTTP 402 (no credit): key set aside"
        else:
            self.consecutive_failures += 1
            if self.consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                self.stopped_because = f"{MAX_CONSECUTIVE_FAILURES} failures in a row"
        return self.stopped_because is None


def _text(row: dict[str, Any]) -> str:
    return " ".join(
        str(row.get(k) or "") for k in ("topics", "topic", "title", "body")
    ).lower()


def is_data_center(row: dict[str, Any]) -> bool:
    return bool(row.get("data_center")) or "data center" in _text(row).replace("_", " ")


def has_public_comment(row: dict[str, Any]) -> bool:
    if "public_comment" in row:
        return bool(row["public_comment"])
    return "public comment" in _text(row)


def order_meetings(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Data-center meetings first, those with public-comment wording ahead of the rest, then by score (high first).

    Meetings that are not data-center follow, ordered by score. Ties keep newest date first, then video id."""
    items = sorted(rows, key=lambda m: str(m.get("video_id") or ""))
    items.sort(key=lambda m: str(m.get("date") or "")[:10], reverse=True)
    items.sort(key=lambda m: -float(m.get("score") or 0))
    items.sort(
        key=lambda m: (
            not is_data_center(m),
            not (is_data_center(m) and has_public_comment(m)),
        )
    )
    return items


RunOne = Callable[[key_state.KeyRef, dict[str, Any]], str]


def run_workers(
    keys: Sequence[key_state.KeyRef],
    meetings: Sequence[dict[str, Any]],
    run_one: RunOne,
) -> dict[str, Any]:
    """One worker thread per key pulls meetings in order. A 402 puts the meeting back for another key."""
    if any(k.tier != "free" for k in keys):
        raise ValueError("free_daily refuses to start with a key that is not free")
    todo: queue.Queue[dict[str, Any]] = queue.Queue()
    for m in meetings:
        todo.put(m)
    lock = threading.Lock()
    report: dict[str, Any] = {"done": [], "set_aside": [], "stopped": {}}

    def work(ref: key_state.KeyRef) -> None:
        state = WorkerState(ref.name)
        while True:
            try:
                m = todo.get_nowait()
            except queue.Empty:
                return
            outcome = run_one(ref, m)
            with lock:
                if outcome == OK:
                    report["done"].append(m.get("video_id"))
                elif outcome in (CREDIT, QUOTA):
                    todo.put(m)  # another free key (or tomorrow's run) takes it
                    if outcome == CREDIT:
                        report["set_aside"].append(ref.name)
                        logger.warning("{} answered 402: set aside", ref.name)
            if not state.record(outcome):
                with lock:
                    report["stopped"][ref.name] = state.stopped_because
                return

    threads = [threading.Thread(target=work, args=(k,), daemon=True) for k in keys]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    report["left"] = todo.qsize()
    return report


def transcribe_one(ref: key_state.KeyRef, m: dict[str, Any]) -> str:
    """Pass 1 for one meeting on one free key through the existing ``run_transcribe``."""
    from llm.gemini import audio_extract as ae

    ns = argparse.Namespace(
        video_id=m["video_id"],
        minutes=float(m["minutes"]),
        slice_minutes=30,
        place=m.get("place") or "",
        state=m.get("state") or "",
        date=m.get("date") or "",
        roster=None,
        key=ref.name,
        cap_usd=1.0,  # billed dollars; a free key bills 0
        allow_paid_keys=False,
        media_url=m.get("media_url"),
        fallback_url=None,
        no_dropout_check=False,
    )
    code = ae.run_transcribe(ns)
    reason = key_state.set_aside().get(ref.name, {}).get("reason")
    if reason == key_state.REASON_CREDIT:
        return CREDIT
    if code == 5 or reason == key_state.REASON_DAILY:
        return QUOTA
    return OK if code == 0 else FAILED


def load_meetings(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError("--meetings must hold a JSON list")
    return data


def main(
    argv: list[str] | None = None,
    *,
    meeting_source: Callable[[], list[dict[str, Any]]] | None = None,
    run_one: RunOne | None = None,
) -> int:
    p = argparse.ArgumentParser(
        description="Daily Gemini Pass 1 on the free keys (#3973)"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="list the keys and meetings; call nothing",
    )
    p.add_argument(
        "--meetings",
        type=Path,
        help="JSON list of unread meetings (video_id, minutes, place, state, date, ...)",
    )
    p.add_argument(
        "--limit", type=int, default=None, help="plan at most this many meetings"
    )
    args = p.parse_args(argv)

    from llm.gemini import failures as fail

    fail.load_env()
    keys = select_free_keys()
    if meeting_source is not None:
        rows = meeting_source()
    elif args.meetings:
        rows = load_meetings(args.meetings)
    else:
        logger.error("Give --meetings (a JSON list of unread 2026 meetings)")
        return 2
    plan = order_meetings(rows)[: args.limit]

    print(
        f"Free keys ({len(keys)}): "
        + (", ".join(f"{k.name} [{k.tier}]" for k in keys) or "none")
    )
    print(f"Meetings planned: {len(plan)}")
    for i, m in enumerate(plan, 1):
        flags = ("data-center " if is_data_center(m) else "") + (
            "public-comment" if has_public_comment(m) else ""
        )
        print(
            f"{i:>4}. {m.get('video_id')} {m.get('state')} {m.get('place')} {m.get('date')} {flags}".rstrip()
        )
    if args.dry_run:
        return 0
    if not keys:
        logger.error("No working free key: {}", key_state.all_set_aside_message())
        return 3
    report = run_workers(keys, plan, run_one or transcribe_one)
    logger.success(
        "Free daily run: {} read, {} left", len(report["done"]), report["left"]
    )
    for name, why in report["stopped"].items():
        logger.info("{} stopped: {}", name, why)
    if report["set_aside"]:
        logger.warning("Keys set aside (402): {}", ", ".join(report["set_aside"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
