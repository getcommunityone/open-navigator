"""Split a Pass 2 transcript that is over the Claude price tier into turn windows (#3443).

When the full Pass 2 prompt is over 100,000 tokens, the batch used to set the meeting aside
(``analyze_over_tier``). This module sizes consecutive turn windows that each fit under the tier,
and merges the JSON answers so one meeting still produces one report. Turn ids stay global
(:func:`meeting_pass2.number_turns`), so quote checks run on the full transcript after the merge.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from llm.claude.meeting_pass2 import (
    CHARS_PER_TOKEN,
    NumberedTurn,
    estimate_tokens,
    render_transcript,
    window_turns,
)

#: Aim below the 100k tier; token density varies between windows.
SAFETY = 0.85
#: Place / date header and the "part k of n" note in the user message.
USER_OVERHEAD_TOKENS = 200


def fixed_prompt_tokens(system_chars: int) -> int:
    """Rough token count of the cached system prefix plus the user header (no transcript)."""
    return math.ceil(max(0, system_chars) / CHARS_PER_TOKEN) + USER_OVERHEAD_TOKENS


def transcript_token_budget(*, system_chars: int, limit: int) -> int:
    """How many transcript tokens one window may hold under ``limit`` (with safety margin)."""
    if limit <= 0:
        raise ValueError("limit must be positive")
    budget = int(limit * SAFETY) - fixed_prompt_tokens(system_chars)
    if budget <= 0:
        raise ValueError(
            f"the Pass 2 instructions alone are about {fixed_prompt_tokens(system_chars):,} tokens, "
            f"over the {limit:,}-token price tier"
        )
    return budget


def analyze_windows(
    turns: Sequence[NumberedTurn],
    *,
    system_chars: int,
    limit: int = 100_000,
) -> list[list[NumberedTurn]]:
    """Consecutive turn windows that each keep the Pass 2 prompt under ``limit`` tokens.

    Uses the same turn-boundary split as the sides pass. Raises ``ValueError`` when the fixed
    prefix alone is over the tier (nothing to chunk).
    """
    if not turns:
        return []
    budget = transcript_token_budget(system_chars=system_chars, limit=limit)
    # One window is enough when the whole transcript already fits the budget.
    if estimate_tokens(render_transcript(turns)) <= budget:
        return [list(turns)]
    return window_turns(turns, max_tokens=budget)


def build_chunk_user(
    *,
    place: str,
    state: str,
    meeting_date: str,
    window: Sequence[NumberedTurn],
    part: int,
    parts: int,
) -> str:
    """User message for one window: report only what happens in these turns."""
    first, last = window[0].turn_id, window[-1].turn_id
    note = (
        f"Part {part} of {parts} (turns {first} to {last}). Other parts are analyzed separately; "
        "report only what happens in these turns. Keep the turn ids exactly as shown."
    )
    return (
        f"Place: {place}, {state}. Meeting date: {meeting_date}. {note}\n\n"
        f"Transcript:\n{render_transcript(window)}"
    )


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def merge_pass2_answers(parts: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """One Pass 2 JSON object from consecutive window answers.

    Item ids are renumbered globally (``I1``, ``I2``, …) so votes from later windows stay linked.
    Summaries are joined; the first window's ``meeting`` block wins when later ones disagree.
    """
    usable = [p for p in parts if isinstance(p, dict) and p]
    if not usable:
        return {}
    if len(usable) == 1:
        return dict(usable[0])

    titles: list[str] = []
    texts: list[str] = []
    stated: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    votes: list[dict[str, Any]] = []
    sides: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []
    missed: list[dict[str, Any]] = []
    meeting = dict(_as_dict(usable[0].get("meeting")))

    item_n = 0
    for part in usable:
        summary = _as_dict(part.get("summary"))
        if title := str(summary.get("title") or "").strip():
            titles.append(title)
        if text := str(summary.get("text") or "").strip():
            texts.append(text)
        id_map: dict[str, str] = {}
        for item in _as_list(part.get("items")):
            if not isinstance(item, dict):
                continue
            item_n += 1
            new_id = f"I{item_n}"
            old = str(item.get("item_id") or "")
            if old:
                id_map[old] = new_id
            items.append({**item, "item_id": new_id})
        for vote in _as_list(part.get("votes")):
            if not isinstance(vote, dict):
                continue
            old = str(vote.get("item_id") or "")
            votes.append({**vote, "item_id": id_map.get(old, old)})
        for claim in _as_list(summary.get("stated_outcomes")):
            if not isinstance(claim, dict):
                continue
            old = str(claim.get("item_id") or "")
            stated.append({**claim, "item_id": id_map.get(old, old)})
        sides.extend(s for s in _as_list(part.get("sides")) if isinstance(s, dict))
        flags.extend(f for f in _as_list(part.get("flags")) if isinstance(f, dict))
        missed.extend(m for m in _as_list(part.get("missed_items_audit")) if isinstance(m, dict))
        later_meeting = _as_dict(part.get("meeting"))
        for key in ("body_heard", "place_heard", "date_heard"):
            if not meeting.get(key) and later_meeting.get(key):
                meeting[key] = later_meeting[key]
                meeting[f"{key}_turn"] = later_meeting.get(f"{key}_turn")
        if "is_public_meeting" not in meeting and "is_public_meeting" in later_meeting:
            meeting["is_public_meeting"] = later_meeting["is_public_meeting"]

    return {
        "summary": {
            "title": titles[0] if len(titles) == 1 else " / ".join(titles)[:120],
            "text": " ".join(texts),
            "stated_outcomes": stated,
        },
        "meeting": meeting,
        "items": items,
        "votes": votes,
        "sides": sides,
        "flags": flags,
        "missed_items_audit": missed,
        "_chunked": {"chunks": len(usable)},
    }
