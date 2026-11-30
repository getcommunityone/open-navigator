"""Split a long meeting transcript into parts that each fit a prompt budget, and merge the answers (#1574).

The light analysis on Claude refuses a prompt over the long-prompt price tier (100,000 tokens, billed at
five times the rate above it), and a very long meeting can also make one answer run past the output cap.
Both are fixed the same way: send the transcript in consecutive parts, each with the same instructions
and context, then merge the Part 1 answers into one analysis.

Pure functions; the model call lives in ``meeting_transcript_policy``.
"""

from __future__ import annotations

import math
import re
from typing import Any

#: The header ``build_transcript_block`` writes before the transcript lines.
TRANSCRIPT_MARKER = "=== TRANSCRIPT ===\n"
_TRANSCRIPT_HEADER = re.compile(
    r"^=== TRANSCRIPT(?: \(part [^\n]*\))? ===\n", re.MULTILINE
)
#: Rough characters per token for English transcripts, used only for the up-front check.
CHARS_PER_TOKEN = 3.5
#: Aim below the limit: token counts per character vary between parts.
SAFETY = 0.85


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text or "") / CHARS_PER_TOKEN)


def transcript_body(block: str) -> tuple[str, str]:
    """``(prefix, body)``: everything before the transcript lines (hints, official record, source
    note) and the lines themselves. Reads a part's header too (``=== TRANSCRIPT (part 1 of 2 ...) ===``)."""
    text = block or ""
    matches = list(_TRANSCRIPT_HEADER.finditer(text))
    if not matches:
        return "", text
    last = matches[-1]
    return text[: last.start()], text[last.end() :]


def chunks_needed(
    *, prompt_tokens: int, limit: int, prompt_chars: int, body_chars: int
) -> int:
    """How many transcript parts keep each prompt under ``limit`` tokens.

    The fixed part of the prompt (instructions, hints, official record) is repeated in every part;
    only the transcript lines are divided. Raises ``ValueError`` when the fixed part alone is over."""
    if prompt_tokens <= 0 or limit <= 0:
        raise ValueError("prompt_tokens and limit must be positive")
    chars_per_token = prompt_chars / prompt_tokens
    fixed_chars = max(0, prompt_chars - body_chars)
    budget_chars = limit * SAFETY * chars_per_token - fixed_chars
    if budget_chars <= 0:
        raise ValueError(
            f"the prompt without its transcript is about {math.ceil(fixed_chars / chars_per_token):,} tokens, "
            f"over the {limit:,}-token budget"
        )
    return max(2, math.ceil(body_chars / budget_chars))


def split_transcript_block(block: str, parts: int) -> list[str]:
    """``parts`` consecutive transcript blocks of about equal length, each with the full prefix.

    Lines are never split, so a block may hold one long line on its own. Fewer blocks come back
    when there are fewer lines than ``parts``."""
    prefix, body = transcript_body(block)
    lines = body.rstrip("\n").split("\n") if body.strip() else []
    if parts <= 1 or len(lines) <= 1:
        return [block]
    target = sum(len(line) + 1 for line in lines) / parts
    groups: list[list[str]] = []
    cur: list[str] = []
    size = 0
    for line in lines:
        cur.append(line)
        size += len(line) + 1
        if size >= target and len(groups) < parts - 1:
            groups.append(cur)
            cur, size = [], 0
    if cur:
        groups.append(cur)
    n = len(groups)
    return [
        f"{prefix}=== TRANSCRIPT (part {i} of {n}; the other parts are analyzed separately, so report only "
        f"what happens in this part) ===\n" + "\n".join(g) + "\n"
        for i, g in enumerate(groups, 1)
    ]


# --- merging --------------------------------------------------------------------------------------
_NAME_KEYS = (
    "full_name",
    "name",
    "org_name",
    "title",
    "label",
    "place_name",
    "address",
)


def _entity_ids(entity: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        (k, v)
        for k, v in entity.items()
        if k.endswith("_id") and isinstance(v, str) and v.strip()
    ]


def _entity_name(entity: dict[str, Any]) -> str:
    for key in _NAME_KEYS:
        val = entity.get(key)
        if isinstance(val, str) and val.strip():
            return " ".join(val.casefold().split())
    return ""


def _rewrite(value: Any, mapping: dict[str, str]) -> Any:
    """Replace every string equal to an old id with its new id, anywhere in the value."""
    if isinstance(value, str):
        return mapping.get(value, value)
    if isinstance(value, list):
        return [_rewrite(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: _rewrite(v, mapping) for k, v in value.items()}
    return value


def merge_part1_analyses(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """One Part 1 analysis from the answers for consecutive transcript parts.

    ``meeting`` comes from the first part, with the parts' summaries joined in order. List fields are
    concatenated in part order. An entity that a later part repeats (same name in the same list, e.g.
    the same council member) is kept once and the later part's references point at the first one; any
    other id that collides with an earlier part's id is suffixed ``_p<n>`` with every reference to it
    in that part rewritten. A note (``_note``/``_error``) is kept from the first part that has one.
    """
    if not parts:
        raise ValueError("no parts to merge")
    merged: dict[str, Any] = {}
    seen_ids: set[str] = set()
    by_name: dict[tuple[str, str], str] = {}  # (list key, name) -> id kept
    summaries: list[str] = []
    for n, part in enumerate(parts, 1):
        if not isinstance(part, dict):
            continue
        mapping: dict[str, str] = {}
        drop: set[int] = set()
        for key, val in part.items():
            if not isinstance(val, list):
                continue
            for idx, entity in enumerate(val):
                if not isinstance(entity, dict):
                    continue
                # The entity's own id is its first ``*_id`` field; later ``*_id`` fields are references.
                ids = _entity_ids(entity)
                own = ids[0][1] if ids else None
                name = _entity_name(entity)
                if (
                    n > 1
                    and name
                    and key not in ("decisions", "uncontested_items")
                    and (key, name) in by_name
                ):
                    if own is not None:
                        mapping[own] = by_name[(key, name)]
                    drop.add(id(entity))
                    continue
                if own is None:
                    continue
                new = own
                if own in seen_ids and n > 1:
                    new = f"{own}_p{n}"
                    mapping[own] = new
                seen_ids.add(new)
                if name:
                    by_name.setdefault((key, name), new)
        part = {
            k: [e for e in v if id(e) not in drop] if isinstance(v, list) else v
            for k, v in part.items()
        }
        part = _rewrite(part, mapping) if mapping else part
        meeting = part.get("meeting")
        if isinstance(meeting, dict):
            summary = meeting.get("meeting_summary")
            if isinstance(summary, str) and summary.strip():
                summaries.append(summary.strip())
            if "meeting" not in merged:
                merged["meeting"] = dict(meeting)
        for key, val in part.items():
            if key == "meeting":
                continue
            if isinstance(val, list):
                merged.setdefault(key, [])
                if isinstance(merged[key], list):
                    merged[key].extend(val)
            elif key not in merged or merged[key] in (None, "", {}, []):
                merged[key] = val
    if "meeting" in merged and len(summaries) > 1:
        merged["meeting"]["meeting_summary"] = " ".join(summaries)
    merged.setdefault("decisions", [])
    return merged
