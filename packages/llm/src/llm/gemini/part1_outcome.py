"""What a Part 1 (light/full analysis) reply means, and why a stored analysis error happened (#1574).

Two jobs, one vocabulary:

* ``parse_model_json`` / ``classify_part1`` read one model reply. They accept the shapes saved
  failures actually have (a closed or unclosed code fence, a top-level list, braces inside strings,
  a stray ``,"`` before a closer) and tell a reply that was cut off at the output-token cap apart from
  one that is malformed. A model note next to real items (``"_error": "Video not directly
  accessible; analysis based on transcript captions only."``) is a note, not a failure, and a valid
  meeting with no items is a result, not an error.
* ``classify_analysis_error`` groups the text stored in ``policy_analysis_error`` for the Batch Job
  Status failure page, with how each group can be fixed: re-run (billed), restamp from the saved
  analysis (free) or not at all.

Standard library only: the API imports this module.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

# --- error texts the pipeline writes to policy_analysis_error -------------------------------------
PARSE_ERROR = "Could not parse meeting JSON (expected meeting + decisions[])"
LEGACY_NO_ITEMS_ERROR = "No decisions or uncontested items extracted from transcript."
TRUNCATED_PREFIX = "Model output was cut off before the JSON ended"
DECLINED_PREFIX = "Model declined: "
NOTE_ONLY_PREFIX = "Model returned only a note, no meeting JSON: "
NOT_A_MEETING_PREFIX = "Not a governance meeting: "

#: Keys a model uses for a free-text remark about the analysis.
NOTE_KEYS = ("_error", "_note")


def truncated_error(response_chars: int) -> str:
    return (
        f"{TRUNCATED_PREFIX} ({response_chars:,} chars); "
        "retry with --chunk-prompt-tokens so each part's answer fits"
    )


# --- tolerant JSON reading ------------------------------------------------------------------------
_FENCE_OPEN = re.compile(r"```[ \t]*(?:json|JSON)?[ \t]*\r?\n?")
# A stray quote before a closer: ``"label":"x","}`` (claude-haiku-5-5, 2026-11-29).
_STRAY_QUOTE = re.compile(r',\s*"\s*(?=[}\]])')
_TRAILING_COMMA = re.compile(r",\s*(?=[}\]])")


def strip_code_fence(text: str) -> str:
    """The body of the first code fence, or the text unchanged. An unclosed fence (a reply cut off
    mid-JSON) yields everything after its opening line."""
    raw = text or ""
    m = _FENCE_OPEN.search(raw)
    if not m:
        return raw
    body = raw[m.end() :]
    close = body.find("```")
    return body[:close] if close >= 0 else body


@dataclass
class ParsedReply:
    """``obj`` is the decoded JSON (``None`` when nothing decoded). ``truncated`` means the reply ends
    inside an open object or list; ``obj`` is then a best-effort salvage of the complete members."""

    obj: Any = None
    truncated: bool = False
    repaired: bool = False


def _scan(
    text: str, start: int
) -> tuple[int | None, list[str], list[tuple[int, tuple[str, ...]]]]:
    """Walk one JSON value from ``text[start]`` (``{`` or ``[``), aware of strings and escapes.

    Returns ``(end, open_stack, cuts)``: ``end`` is the index just past the value's closing bracket
    (``None`` when the text ends first), ``open_stack`` the closers still owed at the end of the
    text, and ``cuts`` the recent places where the text can be cut and closed: just before a comma
    between members, or just after a member that closed, with the closers owed there."""
    stack: list[str] = []
    cuts: list[tuple[int, tuple[str, ...]]] = []
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if not stack or stack[-1] != ch:
                return None, stack, cuts  # mismatched: malformed, not truncated
            stack.pop()
            if not stack:
                return i + 1, [], cuts
            cuts.append((i + 1, tuple(stack)))
        elif ch == ",":
            cuts.append((i, tuple(stack)))
        if len(cuts) > 400:
            del cuts[:200]
    return None, stack, cuts


def _salvage(text: str, cuts: list[tuple[int, tuple[str, ...]]]) -> Any:
    """Close a cut-off value at the latest cut that decodes."""
    for pos, owed in reversed(cuts[-60:]):
        candidate = text[:pos] + "".join(reversed(owed))
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None


def parse_model_json(text: str) -> ParsedReply:
    """Best-effort JSON from one model reply. Strict first, then light repairs, then truncation."""
    body = strip_code_fence(text or "")
    starts = [i for i in (body.find("{"), body.find("[")) if i >= 0]
    if not starts:
        return ParsedReply()
    start = min(starts)
    decoder = json.JSONDecoder()
    try:
        return ParsedReply(obj=decoder.raw_decode(body, start)[0])
    except json.JSONDecodeError:
        pass
    fixed = _TRAILING_COMMA.sub("", _STRAY_QUOTE.sub("", body[start:]))
    try:
        return ParsedReply(obj=decoder.raw_decode(fixed, 0)[0], repaired=True)
    except json.JSONDecodeError:
        pass
    end, owed, cuts = _scan(fixed, 0)
    if end is None and owed:
        return ParsedReply(obj=_salvage(fixed, cuts), truncated=True, repaired=True)
    return ParsedReply()


def coerce_part1_root(obj: Any) -> dict[str, Any] | None:
    """The Part 1 object inside a reply: the dict itself, the first dict of a top-level list that
    looks like one, or the value under a single wrapper key (``{"analysis": {...}}``)."""
    if isinstance(obj, list):
        dicts = [o for o in obj if isinstance(o, dict)]
        for o in dicts:
            if "meeting" in o or "decisions" in o:
                return o
        return dicts[0] if dicts else None
    if not isinstance(obj, dict):
        return None
    if "meeting" in obj or "decisions" in obj or any(k in obj for k in NOTE_KEYS):
        return obj
    if len(obj) == 1:
        inner = next(iter(obj.values()))
        if isinstance(inner, dict) and ("meeting" in inner or "decisions" in inner):
            return inner
    return obj


# --- what a model's note says ---------------------------------------------------------------------
_NON_MEETING = re.compile(
    r"not (?:a|an) (?:public |government(?:al)? |governance |official |council |board )?meeting"
    r"|(?:does not|doesn't|did not) (?:contain|include|appear to (?:be|contain)) (?:any |a |an )?"
    r"(?:discernible |recognizable |identifiable |actual |clear )?(?:governance|government|public meeting|council meeting)"
    r"|no governance (?:meeting|content|discussion)"
    r"|(?:is|appears to be) (?:a |an )?(?:promotional|advertisement|news (?:report|segment|story)|podcast|"
    r"training video|personal vlog|music video|sports broadcast|graduation)",
    re.IGNORECASE,
)
_ACCESS_CAVEAT = re.compile(
    r"video (?:was |is |could )?(?:not|n't|could not be|cannot be) (?:directly |be )?(?:accessed|accessible|access|watched)"
    r"|not (?:directly )?(?:accessed|accessible)"
    r"|(?:based|relies|performed) (?:solely |only |entirely )?on (?:the )?(?:provided |caption |automatic )?"
    r"(?:caption )?transcript"
    r"|transcript[- ](?:text )?only|captions? only|from (?:the )?transcript (?:text )?only",
    re.IGNORECASE,
)
_REFUSAL = re.compile(
    r"^\s*(?:i am sorry|i'm sorry|i cannot|i can't|i am unable|i'm unable)\b",
    re.IGNORECASE,
)


def is_non_meeting_verdict(text: str | None) -> bool:
    """The model says the recording is not a governance meeting (a promo, news clip, podcast …)."""
    return bool(text and _NON_MEETING.search(text))


def is_access_caveat(text: str | None) -> bool:
    """The model says it worked from the transcript because it could not watch the video."""
    return bool(text and _ACCESS_CAVEAT.search(text))


def looks_like_refusal(text: str | None) -> bool:
    return bool(text and _REFUSAL.search(text))


def _one_line(text: str, limit: int = 300) -> str:
    return " ".join(str(text).split())[:limit]


# --- one reply's outcome --------------------------------------------------------------------------
@dataclass
class Part1Outcome:
    """``kind``: ok | no_items | not_a_meeting | truncated | declined | note_only | unparsed.

    ``ok`` and ``no_items`` are analyzed (stamped as success). ``not_a_meeting`` is the only kind
    that may mark the bronze transcript excluded. The rest are failures with ``error`` text."""

    kind: str
    root: dict[str, Any] | None = None
    note: str | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def analyzed(self) -> bool:
        return self.kind in ("ok", "no_items")


def _items(root: dict[str, Any]) -> int:
    n = 0
    for key in ("decisions", "uncontested_items"):
        val = root.get(key)
        if isinstance(val, list):
            n += len(val)
    return n


def model_note(root: dict[str, Any] | None) -> str | None:
    if not isinstance(root, dict):
        return None
    for key in NOTE_KEYS:
        val = root.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def classify_part1(
    root: dict[str, Any] | None, *, response_text: str, truncated: bool = False
) -> Part1Outcome:
    """Decide what one reply means. ``root`` comes from ``coerce_part1_root``."""
    if truncated:
        salvaged = _items(root) if isinstance(root, dict) else 0
        return Part1Outcome(
            "truncated",
            error=truncated_error(len(response_text or "")),
            extra={"salvaged_items": salvaged},
        )
    if not isinstance(root, dict):
        if looks_like_refusal(response_text):
            return Part1Outcome(
                "declined", error=DECLINED_PREFIX + _one_line(response_text)
            )
        return Part1Outcome("unparsed", error=PARSE_ERROR)
    note = model_note(root)
    if root.get("_not_a_meeting") is True and _items(root) == 0:
        return Part1Outcome(
            "not_a_meeting",
            root=root,
            note=note,
            error=NOT_A_MEETING_PREFIX + _one_line(note or "Explicit model verdict"),
        )
    if not isinstance(root.get("meeting"), dict):
        if note and is_non_meeting_verdict(note):
            return Part1Outcome(
                "not_a_meeting",
                root=root,
                note=note,
                error=NOT_A_MEETING_PREFIX + _one_line(note),
            )
        if note:
            return Part1Outcome(
                "note_only",
                root=root,
                note=note,
                error=NOTE_ONLY_PREFIX + _one_line(note),
            )
        return Part1Outcome("unparsed", root=root, error=PARSE_ERROR)
    for key in ("decisions", "uncontested_items"):
        if key in root and root[key] is not None and not isinstance(root[key], list):
            return Part1Outcome("unparsed", root=root, error=PARSE_ERROR)
    if _items(root) > 0:
        return Part1Outcome("ok", root=root, note=note)
    if (
        root.get("_error")
        and not root.get("_note")
        and note
        and is_non_meeting_verdict(note)
    ):
        return Part1Outcome(
            "not_a_meeting",
            root=root,
            note=note,
            error=NOT_A_MEETING_PREFIX + _one_line(note),
        )
    return Part1Outcome("no_items", root=root, note=note)


def apply_note(payload: dict[str, Any], note: str | None) -> dict[str, Any]:
    """Move a model note out of ``_error``/``_note`` into ``analysis_note``, so ``_error`` keeps
    meaning "this analysis failed" for every reader downstream."""
    for key in NOTE_KEYS:
        payload.pop(key, None)
    if note:
        payload["analysis_note"] = note[:2000]
    return payload


# --- grouping stored errors for the failure page --------------------------------------------------
# (key, label, advice, fix). fix: "rerun" = a billed re-run can work (re-queue from the CLI);
# "restamp" = the code no longer treats this as a failure, restamp from the saved file for free;
# "none" = nothing to retry.
_RESTAMP_CMD = "python -m llm.gemini.restamp_policy_outcomes"
ANALYSIS_GROUPS: list[tuple[str, str, str, str]] = [
    (
        "truncated",
        "Model output cut off at the token limit",
        (
            f"The answer ran past the output cap. Re-queue with `{_RESTAMP_CMD} --requeue truncated --apply`, then re-run "
            "analysis with --chunk-prompt-tokens (billed: needs the owner's yes)."
        ),
        "rerun",
    ),
    (
        "parse_failed",
        "Could not parse the model's JSON",
        (
            "Saved replies show these are almost all answers cut off at the output cap. The parser now reads fences, lists "
            f"and small JSON slips. Re-queue with `{_RESTAMP_CMD} --requeue parse_failed --apply`, then re-run with "
            "--chunk-prompt-tokens (billed: needs the owner's yes)."
        ),
        "rerun",
    ),
    (
        "over_tier",
        "Prompt over the long-prompt price tier",
        (
            "The transcript is now split into parts that each fit, and the answers are merged. These videos were never "
            "sent, so the next analyze run picks them up again (billed: needs the owner's yes)."
        ),
        "rerun",
    ),
    (
        "network",
        "Network drop or server overload",
        "Transient. Mid-stream drops are now retried with backoff. The next analyze run picks them up again (billed).",
        "rerun",
    ),
    (
        "rate_limit",
        "Rate limited or over quota",
        "Transient. Run fewer jurisdictions in parallel; the next analyze run picks them up again (billed).",
        "rerun",
    ),
    (
        "model_note",
        "A model note, not an error",
        (
            "The model wrote a remark (often 'video not accessed; analysis based on the transcript') in the error field "
            f"next to real decisions. Fixed in code. `{_RESTAMP_CMD} --apply` restamps them from the saved files (free)."
        ),
        "restamp",
    ),
    (
        "no_items",
        "Analyzed: no decisions in this meeting",
        f"A valid result with nothing to extract, not an error. `{_RESTAMP_CMD} --apply` stamps them analyzed (free).",
        "restamp",
    ),
    (
        "persist_failed",
        "Analysis saved, bronze write crashed (no event id)",
        (
            f"The analysis succeeded; a NULL event_id crashed the bronze write. Fixed in code. `{_RESTAMP_CMD} --apply` "
            "clears the error (free)."
        ),
        "restamp",
    ),
    (
        "note_only",
        "Model returned only a note, no analysis",
        f"No meeting JSON came back. Re-queue with `{_RESTAMP_CMD} --requeue note_only --apply` (billed re-run).",
        "rerun",
    ),
    (
        "not_a_meeting",
        "Not a governance meeting",
        "The model says the recording is a promo, news clip or similar. Nothing to retry.",
        "none",
    ),
    (
        "model_declined",
        "Model declined (transcript empty or too short)",
        "The transcript did not hold a meeting the model could read. Fix the transcript first; a re-run alone will not help.",
        "none",
    ),
    (
        "other",
        "Other",
        "Not recognised. Read the raw text below; if it repeats, it needs its own group.",
        "none",
    ),
]
ANALYSIS_GROUP_META: dict[str, tuple[str, str, str]] = {
    k: (lbl, adv, fix) for k, lbl, adv, fix in ANALYSIS_GROUPS
}

_RATE = (
    "429",
    "rate limit",
    "rate_limit",
    "resource_exhausted",
    "quota",
    "too many requests",
)
_NETWORK = (
    "peer closed connection",
    "incomplete chunked read",
    "connection error",
    "connection reset",
    "connection aborted",
    "server disconnected",
    "remoteprotocolerror",
    "timed out",
    "timeout",
    "overloaded",
    "unavailable",
    "internal server error",
    "bad gateway",
    "transient",
    " 500",
    " 502",
    " 503",
    " 504",
    " 529",
)


def classify_analysis_error(text: str | None) -> str:
    """Group key for one stored analysis error (``ANALYSIS_GROUPS``)."""
    raw = (text or "").strip()
    low = raw.lower()
    if not low:
        return "other"
    if low.startswith(
        (TRUNCATED_PREFIX.lower(), "claude output was cut off at max_tokens=")
    ):
        return "truncated"
    if low.startswith("could not parse") or "json invalid" in low:
        return "parse_failed"
    if "price tier" in low:
        return "over_tier"
    if low.startswith(NOT_A_MEETING_PREFIX.lower()):
        return "not_a_meeting"
    if low.startswith(DECLINED_PREFIX.lower()):
        return "model_declined"
    if low.startswith(NOTE_ONLY_PREFIX.lower()):
        return "note_only"
    if "int() argument must be" in low and "nonetype" in low:
        return "persist_failed"
    if low == LEGACY_NO_ITEMS_ERROR.lower():
        return "no_items"
    if _looks_like_exception(low):
        if any(w in low for w in _RATE):
            return "rate_limit"
        if any(w in low for w in _NETWORK):
            return "network"
        return "other"
    # A sentence the model wrote, stored in the error column by the old pipeline.
    if is_non_meeting_verdict(raw):
        return "not_a_meeting"
    if is_access_caveat(raw) or any(h in low for h in _PROSE_HINTS):
        return "model_note"
    if looks_like_refusal(raw):
        return "model_declined"
    return "other"


_PROSE_HINTS = (
    "the provided transcript",
    "the transcript",
    "the meeting",
    "analysis",
    "the video",
    "caption",
)
_EXCEPTION_HINTS = (
    "error code",
    "call failed",
    "failed after",
    "http ",
    "{'error'",
    '{"error"',
    "traceback",
    "exception",
    "errno",
    "peer closed connection",
    "incomplete chunked read",
    "connection error",
    "request timed out",
    "canceling statement",
    'relation "',
    "does not exist",
    "internal error",
)


def _looks_like_exception(low: str) -> bool:
    """An exception or API error message, not a sentence the model wrote about the meeting."""
    return any(h in low for h in _EXCEPTION_HINTS) or bool(
        re.match(r"^\d{3}\s+[A-Z_]+", low.upper())
    )


def analysis_group_retryable(key: str) -> bool:
    return ANALYSIS_GROUP_META.get(key, ("", "", "none"))[2] != "none"
