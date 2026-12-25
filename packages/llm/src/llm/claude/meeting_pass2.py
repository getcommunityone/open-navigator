"""Pass 2 of the meeting extraction (#3042, plan #3040 section 4c): analysis of a stored transcript, on Claude.

Pass 1 (``llm.gemini.audio_extract transcribe``) turns a meeting video into verbatim speaker turns, once. Pass 2 reads
those turns as text and returns the required short summary, the items and votes, the body and place heard, and the
sides speakers took on the Tier 1 sub-questions. It runs on ``claude-haiku-5-5`` (owner, 2026-12-10); a meeting whose
Haiku answer fails the checks below is re-run once on ``claude-sonnet-5-5``.

The checks are made in code, never by asking a model:

- **Quotes (G7).** Every for / against / asked_question side carries a verbatim quote and the ``turn_id`` it came from.
  A side whose quote is not in that turn, or whose speaker is not that turn's speaker, is dropped.
- **Outcome from votes (G13).** Each item's outcome is derived here from its vote, not taken from the summary's
  prose (:func:`derive_outcome` has the exact rule). When the vote has a tally, the tally decides: a missing or
  unclear result is filled from it (more ayes than nays passes); a stated passed or failed it contradicts, a stated
  result outside OUTCOMES, or a stated no_vote is a contradiction; tabled, continued and withdrawn stand when their
  motion's tally carries and are a contradiction when it doesn't. A count that is given but isn't a number is a
  problem. A vote on an item the answer doesn't list is a problem, and so are ``votes`` that isn't a list, a vote that
  isn't an object, and two votes on one item that disagree (the item is then ``unclear``). The summary lists the outcome it states for each
  item it mentions; a stated outcome that differs from the derived one is a contradiction.
- **Required summary.** A title and text, both non-empty.

``needs_escalation`` says whether a Haiku answer must be re-run on Sonnet: unparseable JSON, a missing summary, any
contradiction or vote problem (a result against its tally, a result the tally can't confirm, a count that isn't a
number, a vote on an unlisted item, or a summary against the votes), or more than
one in five quoted sides dropped. A supermajority vote or a chair's tie-break that a plain count misreads therefore
fails the checks and is left for review rather than kept on the model's word.

A failed *transport* is not a failed check (#3097). A dropped connection, a timeout or an empty reply, and a reply that
isn't JSON at all, are retried once on the same model (:func:`next_action`); only a reply that parsed and failed a content
check above (quote, speaker, outcome, orphan vote, summary) goes to Sonnet. The fixed instructions are a cached prefix
(:func:`build_system_blocks`), and the cost prices cache reads and writes separately (:func:`cost_usd`).

Long hearings are read for sides in windows (#3255): ``python -m llm.claude.meeting_pass2 sides`` (see the "Sides
pass" section at the end of this module). One pass over a 1,689-turn hearing listed 6 of the 39 residents who spoke on
data centers, so the sides are read again, window by window, and the share of residents who got a side is checked.

Full names stay in bronze and the cache; served data applies "First L." (AGENTS.md "Privacy and data ethics").
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from loguru import logger

#: pass2-v5 (#3345) asks for the date heard. v2 to v4 are the sides pass (:data:`SIDES_PROMPT_VERSION`).
PROMPT_VERSION = "pass2-v5"
#: Every version of this whole-meeting prompt, for finding a saved read: an earlier read is never paid for again.
READ_VERSIONS = ("pass2-v1", PROMPT_VERSION)
DEFAULT_MODEL = "claude-haiku-5-5"
ESCALATION_MODEL = "claude-sonnet-5-5"

#: Output cap per call, thinking included. The cost cap is checked against this, so the estimate is a true upper
#: bound; an answer cut off here fails the checks and escalates.
MAX_OUTPUT_TOKENS = 16_000

SIDES = ("for", "against", "asked_question", "no_side", "unclear")
QUOTED_SIDES = ("for", "against", "asked_question")
OUTCOMES = (
    "passed",
    "failed",
    "tabled",
    "continued",
    "withdrawn",
    "no_vote",
    "unclear",
)
#: Words a model may use for an outcome, mapped onto OUTCOMES before comparing.
OUTCOME_SYNONYMS = {
    "approved": "passed",
    "adopted": "passed",
    "carried": "passed",
    "pass": "passed",
    "denied": "failed",
    "rejected": "failed",
    "defeated": "failed",
    "fail": "failed",
    "postponed": "continued",
    "deferred": "continued",
    "no vote": "no_vote",
    "none": "no_vote",
}
QUOTE_MIN_WORDS = 5
LEGISLATION_TYPES = (
    "resolution",
    "ordinance",
    "ordinance_amendment",
    "rezoning",
    "other",
)
MAX_DROPPED_SHARE = 0.2


@dataclass(frozen=True)
class NumberedTurn:
    turn_id: str
    t0_sec: int
    speaker: str
    role: str
    name: str
    text: str


def number_turns(turns: Sequence[Any]) -> list[NumberedTurn]:
    """Give each Pass 1 turn (anything with t0_sec, speaker, role, name, text) a stable id T1, T2 ... in time order."""
    ordered = sorted(enumerate(turns), key=lambda it: (it[1].t0_sec, it[0]))
    return [
        NumberedTurn(f"T{i}", t.t0_sec, t.speaker, t.role, t.name, t.text)
        for i, (_, t) in enumerate(ordered, start=1)
    ]


def clock(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def render_transcript(turns: Sequence[NumberedTurn]) -> str:
    """One line per turn: 'T12 [1:02:03] s2:S1 (official; Mayor Marks): text'."""
    lines = []
    for t in turns:
        who = t.role if t.name in ("", "-") else f"{t.role}; {t.name}"
        lines.append(f"{t.turn_id} [{clock(t.t0_sec)}] {t.speaker} ({who}): {t.text}")
    return "\n".join(lines)


def build_system(subquestions: Sequence[tuple[str, str, str]]) -> str:
    """The fixed instructions: the same for every meeting, so the API can cache them."""
    questions = "\n".join(
        f'- {slug} [{topic}]: "for" means for: {verb}'
        for topic, slug, verb in subquestions
    )
    outcomes = ", ".join(OUTCOMES)
    return f"""You analyse the transcript of a public local government meeting. The transcript was made from the
meeting video; each line is one speaker turn with a turn id, a time, a speaker label, a role and a name if one was heard.

Sub-questions (each has a fixed direction; "for" always means for the phrase):
{questions}

Rules:
- Use only what the transcript says. Never guess a name, a role, a vote or a side.
- meeting: what the speakers themselves say. body_heard, place_heard and date_heard come from the transcript only, never
  from the "Place" and "Meeting date" line before it. date_heard is the date a speaker says this meeting is held on
  ("this is the regular meeting of March 3rd, 2026"), not the date of another meeting, a deadline or a past event. If
  no year is said, use the year of the "Meeting date" line. If no date is said for this meeting, it is null.
- items: the agenda items the body took up, in order, each with the turn_id where it starts. citation is the
  resolution or ordinance number if one is read out. legislation_type is resolution, ordinance, ordinance_amendment,
  rezoning or other, or null if not said. topic_id is one of the sub-questions' topics, or null.
- votes: one per item the body disposed of (voted on, tabled, continued or withdrawn). result is what happened to the
  item: {outcomes}. ayes, nays and abstain are the heard count on the motion (a roll call, or "all in favor" with a
  count), else null. If the chair declares a result that the count alone would not give (a supermajority, a tie broken
  by the chair), result is what the chair declared.
- sides: for each speaker who took a side on a sub-question, one entry per speaker and sub-question. side is for,
  against, asked_question, no_side or unclear. There is no "neutral". For for, against and asked_question, quote is
  REQUIRED: copy 5 to 30 consecutive words exactly as they appear in that speaker's turn, and give that turn's turn_id
  and the speaker label shown on it. Read sides only for the sub-questions listed above. Give no side for a speaker
  you flag below.
- Keep what the body decided (votes) apart from what speakers argued (sides).
- Never infer a health condition, religion, immigration status or other sensitive trait. If a speaker describes their
  own illness or personal case, or may be a minor or a student, list the turn_id in flags with the reason.
  Flag a turn even if you also take no side from it.
- summary is REQUIRED: a plain-words title of at most 12 words, and 2 to 3 sentences on what the meeting decided and
  what the public raised. Name no member of the public. In summary.stated_outcomes, list every item whose outcome the
  summary text states, with that outcome as one of: {outcomes}.

Return ONLY one JSON object, no markdown fences, with exactly these keys:
{{
 "summary": {{"title": str, "text": str, "stated_outcomes": [{{"item_id": str, "outcome": str}}]}},
 "meeting": {{"body_heard": str|null, "body_heard_turn": str|null, "place_heard": str|null,
              "place_heard_turn": str|null, "date_heard": "YYYY-MM-DD"|null, "date_heard_turn": str|null,
              "is_public_meeting": bool}},
 "items": [{{"item_id": "I1", "turn_id": str, "title": str, "citation": str|null, "legislation_type": str|null,
             "topic_id": str|null}}],
 "votes": [{{"item_id": str, "turn_id": str, "motion_by": str|null, "second_by": str|null, "ayes": int|null,
             "nays": int|null, "abstain": int|null, "result": str}}],
 "sides": [{{"proposition_slug": str, "speaker_label": str, "side": str, "turn_id": str, "quote": str}}],
 "flags": [{{"turn_id": str, "reason": "possible_minor"|"student"|"individual_case"}}],
 "missed_items_audit": [{{"turn_id": str, "what": str, "why_it_matters": str}}]
}}"""


def build_system_blocks(subquestions: Sequence[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """:func:`build_system` as one content block marked ``cache_control``: the instructions and the sub-question list
    are the cached prefix, the same bytes for every meeting. The transcript goes in the user message, after the
    breakpoint, and is never cached (it never repeats). Keep anything that varies out of this text, or no meeting
    reads the cache."""
    return [
        {
            "type": "text",
            "text": build_system(subquestions),
            "cache_control": {"type": "ephemeral"},
        }
    ]


def build_user(*, place: str, state: str, meeting_date: str, transcript: str) -> str:
    return f"Place: {place}, {state}. Meeting date: {meeting_date}.\n\nTranscript:\n{transcript}"


def parse_json_reply(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("the reply is not a JSON object")  # noqa: TRY004 - check_answer catches ValueError
    return data


_NON_WORD = re.compile(r"[^a-z0-9']+")
_QUOTE_MARK = re.compile(r"(?<![a-z0-9])'|'(?![a-z0-9])")


def normalize(text: str) -> str:
    """Lowercase words separated by single spaces.

    Curly apostrophes become straight. An apostrophe is kept only inside a word ("don't", "o'clock"); used as a quote
    mark it becomes a space, so a quote copied without the marks still matches. Everything else that is not a letter or
    digit becomes a space."""
    text = (text or "").lower().replace("\u2019", "'").replace("\u2018", "'")
    text = _QUOTE_MARK.sub(" ", _NON_WORD.sub(" ", text))
    return " ".join(text.split())


_FILLERS = frozenset({"um", "uh", "uhm", "umm", "er", "erm", "hmm"})
_ELLIPSIS = re.compile(r"\.{2,}|\u2026")


def _squeeze(text: str) -> str:
    """normalize() without spoken fillers (um, uh) and with a stuttered word ("the the") said once, for a quote the
    model tidied up (#3110)."""
    out: list[str] = []
    for word in normalize(text).split():
        if word in _FILLERS or (out and out[-1] == word):
            continue
        out.append(word)
    return " ".join(out)


def quote_in_turn(quote: str, turn_text: str) -> bool:
    """True when the quote's words appear, whole and in order, in the turn ('acceptable' is not in 'unacceptable').

    Haiku often tidies a quote (#3110): it drops an "um", says a stuttered word once, or joins two stretches of one
    turn with "...". Each of those still counts when every word is the speaker's own and in order, so the quote is
    tried exactly first, then without fillers and repeats, then piece by piece around an ellipsis."""
    q = normalize(quote)
    if not q:
        return False
    if f" {q} " in f" {normalize(turn_text)} ":
        return True
    squeezed_turn = f" {_squeeze(turn_text)} "
    pieces = [_squeeze(piece) for piece in _ELLIPSIS.split(quote or "")]
    pieces = [piece for piece in pieces if piece]
    position = 0
    for piece in pieces:
        at = squeezed_turn.find(f" {piece} ", position)
        if at < 0:
            return False
        position = at + len(piece) + 1
    return bool(pieces)


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def flagged_turns(data: dict[str, Any]) -> dict[str, str]:
    """turn_id -> reason for every turn the answer flags (possible minor, student, individual case)."""
    return {
        str(f.get("turn_id")): str(f.get("reason") or "flagged")
        for f in _as_list(data.get("flags"))
        if isinstance(f, dict) and f.get("turn_id")
    }


def same_speaker(label: Any, speaker: str) -> bool:
    """True when ``label`` and ``speaker`` have the same speaker number (``S8``), whatever slice prefix either has.

    This is not a full identity check: ``s1:S8`` and ``s2:S8`` are different voices (labels are per slice) yet both
    pass. The model writes the label for ``s2:S8`` several ways: in full, bare (``S8``), with the transcript's role tag
    copied in (``S8 (public; Ken Austin)``), or with the wrong slice (``s1:S8``) (pilot 12-10), so only the number is
    compared. What keeps a quote on the right person is the rest of ``check_sides``: the cited turn fixes the slice,
    the quote must be in that turn (or the same speaker's neighbour), and the stored label is replaced by that turn's
    own."""
    label = re.sub(r"\s*\(.*\)\s*$", "", str(label or "")).strip()
    return bool(label) and label.rsplit(":", 1)[-1].upper() == speaker.rsplit(":", 1)[-1].upper()


def find_quote_turn(
    quote: str, turn: NumberedTurn, turns: Sequence[NumberedTurn], index: dict[str, int]
) -> NumberedTurn | None:
    """The turn holding ``quote``: the cited one, else the turn just before or after it by the same speaker (the
    model is often off by one when a speaker's words are split over two turns). ``None`` when neither holds it."""
    if quote_in_turn(quote, turn.text):
        return turn
    i = index[turn.turn_id]
    near = [turns[j] for j in (i - 1, i + 1) if 0 <= j < len(turns) and turns[j].speaker == turn.speaker]
    found = [t for t in near if quote_in_turn(quote, t.text)]
    return found[0] if len(found) == 1 else None


def check_sides(
    data: dict[str, Any], turns: Sequence[NumberedTurn], slugs: set[str]
) -> tuple[list, list]:
    """Keep the sides that pass the quote check; return (kept, dropped with a reason each).

    A kept side from a flagged speaker carries ``flagged`` with the reason, so nothing downstream serves it (AGENTS.md:
    minors and individual cases are never quoted or tagged in served data; bronze keeps the record)."""
    by_id = {t.turn_id: t for t in turns}
    index = {t.turn_id: i for i, t in enumerate(turns)}
    flags = flagged_turns(data)
    flagged_speakers = {by_id[t].speaker: r for t, r in flags.items() if t in by_id}
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for side in _as_list(data.get("sides")):
        if not isinstance(side, dict):
            dropped.append({"side": None, "raw": side, "reason": "not an object"})
            continue
        reason = None
        value = side.get("side")
        turn = by_id.get(str(side.get("turn_id") or ""))
        corrected_from = None
        if value not in SIDES:
            reason = f"side {value!r} is not one of {SIDES}"
        elif side.get("proposition_slug") not in slugs:
            reason = "unknown sub-question"
        elif value in QUOTED_SIDES:
            quote = str(side.get("quote") or "")
            if len(normalize(quote).split()) < QUOTE_MIN_WORDS:
                reason = f"quote missing or under {QUOTE_MIN_WORDS} words"
            elif turn is None:
                reason = "turn_id not in the transcript"
            elif not same_speaker(side.get("speaker_label"), turn.speaker):
                reason = "speaker is not the speaker of that turn"
            else:
                holder = find_quote_turn(quote, turn, turns, index)
                if holder is None:
                    reason = "quote not found in that turn"
                elif holder is not turn:
                    corrected_from, turn = turn.turn_id, holder
        if reason:
            dropped.append({**side, "reason": reason})
            continue
        row = {
            **side,
            # The transcript's own label and turn, so the flag lookup and the video time use the real speaker.
            **(
                {"speaker_label": turn.speaker, "turn_id": turn.turn_id}
                if turn is not None
                else {}
            ),
            **({"turn_corrected_from": corrected_from} if corrected_from else {}),
            **(
                {"label_written": side.get("speaker_label")}
                if turn is not None and side.get("speaker_label") != turn.speaker
                else {}
            ),
            "role": turn.role if turn else None,
            "t0_sec": turn.t0_sec if turn else None,
        }
        if "reason_words" in side:
            words, why = checked_reason_words(side.get("reason_words"), value, turn)
            row["reason_words"] = words
            if why:
                row["reason_words_dropped"] = why
        flag = (
            flags.get(str(row.get("turn_id") or ""))
            or flags.get(str(corrected_from or ""))
            or flagged_speakers.get(
                str(row.get("speaker_label") or "")
            )
        )
        if flag:
            row["flagged"] = flag
        kept.append(row)
    return kept, dropped


def checked_reason_words(raw: Any, side: Any, turn: NumberedTurn | None) -> tuple[str | None, str | None]:
    """(reason_words to keep, why they were dropped) for one side (#3581).

    Kept only on a quoted side, when they are 5 to 30 words and appear whole and in order in the side's own turn (the
    one the quote was found in). Anything else is dropped to null with a reason; the side itself always stays."""
    if raw is None:
        return None, None
    text = " ".join(str(raw).split())
    if not text:
        return None, None
    n = len(normalize(text).split())
    if side not in QUOTED_SIDES:
        return None, "reason_words on a side that takes no position"
    if n < QUOTE_MIN_WORDS or n > REASON_WORDS_MAX:
        return None, f"reason_words not {QUOTE_MIN_WORDS} to {REASON_WORDS_MAX} words"
    if turn is None or not quote_in_turn(text, turn.text):
        return None, "reason_words not found in that turn"
    return text, None


def canonical_outcome(value: Any) -> str | None:
    """An outcome word mapped onto OUTCOMES ('approved' -> 'passed'); None when it can't be mapped."""
    word = str(value or "").strip().lower().replace("-", "_")
    if word in OUTCOMES:
        return word
    return OUTCOME_SYNONYMS.get(word.replace("_", " "))


def _count(value: Any) -> int | None:
    """A vote count as an int: an int, a whole-number float or a string of digits; None when it isn't one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value.is_integer() and value >= 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


#: Outcomes whose tally is the vote on a procedural motion (to table, continue or withdraw).
MOTION_OUTCOMES = ("tabled", "continued", "withdrawn")


def derive_outcome(vote: dict[str, Any]) -> tuple[str, str | None]:
    """The item's outcome from its vote, and a problem when the stated result and the tally disagree.

    The tally is ``ayes`` and ``nays``, both counts (an int, a whole float or a string of digits), not both zero. A
    count that is given but isn't one is a problem. With a tally:

    - a missing, empty or ``unclear`` result is filled from the tally (more ayes than nays passes, a tie fails);
    - a stated passed or failed that the tally contradicts returns the tally's outcome and a problem (a rezoning that
      needs two thirds and fails 4-3 is such a case: the checks can't tell it from a misread, so it goes to Sonnet
      and, if it still disagrees, to review);
    - a stated result that isn't one of OUTCOMES ("motion failed", "failed (two-thirds required)") returns the
      tally's outcome and a problem;
    - a stated ``no_vote`` returns the tally's outcome and a problem;
    - tabled, continued and withdrawn are kept when the tally carries (it is the vote on that motion, e.g. 5-0 to
      table); when nays are as many as ayes the motion failed, so the outcome is unclear and a problem is recorded.

    Without a tally the stated result is kept, and a missing or unmappable one is unclear."""
    raw_result = vote.get("result")
    stated = str(raw_result or "").strip()
    result = canonical_outcome(raw_result)
    given = [k for k in ("ayes", "nays") if vote.get(k) is not None]
    ayes, nays = _count(vote.get("ayes")), _count(vote.get("nays"))
    bad = [k for k in given if _count(vote.get(k)) is None]
    if bad:
        return result or "unclear", (
            f"{' and '.join(bad)} {', '.join(repr(vote.get(k)) for k in bad)} is not a count"
        )
    if ayes is None or nays is None or not (ayes or nays):
        return result or "unclear", None
    tally = f"{ayes}-{nays}"
    from_count = "passed" if ayes > nays else "failed"
    if not stated or result == "unclear":
        return from_count, None
    if result is None:
        return from_count, f"stated result {stated!r} is not one of {OUTCOMES}, with a tally {tally}"
    if result == "no_vote":
        return from_count, f"stated result 'no_vote' has a tally {tally}"
    if result in ("passed", "failed"):
        if result != from_count:
            return (
                from_count,
                f"stated result {result!r} contradicts the tally {tally} (supermajority or tie-break?)",
            )
        return result, None
    if result in MOTION_OUTCOMES and nays >= ayes:
        return "unclear", f"stated result {result!r}, but the motion's tally {tally} did not carry"
    return result, None


def derive_outcomes(data: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """item_id -> derived outcome for every listed item; items with no vote are no_vote.

    Also returns the problems, each of which escalates to Sonnet and, if Sonnet answers the same way, to the review
    queue: a result that contradicts its tally; a vote on an item the answer doesn't list (it is left out of the
    outcomes, so a summary claim about it is caught as an unknown item); ``votes`` that isn't a list (a dict keyed by
    item, say: nothing in it is read); a vote that isn't an object; and two votes on one item whose outcomes differ
    (``I<n>: <k> votes disagree (<outcomes>)``). Two real outcomes on one item — an amendment failing before the main
    motion passes, or a motion to table followed by a later vote — trigger this same check: the item is served as
    ``unclear`` (never one of the two picked) until a person or a motion-level schema settles it (#3083)."""
    outcomes = {
        str(i.get("item_id")): "no_vote"
        for i in _as_list(data.get("items"))
        if isinstance(i, dict)
    }
    listed = set(outcomes)
    notes = []
    votes = data.get("votes")
    if votes is not None and not isinstance(votes, list):
        notes.append(f"votes is not a list (got {type(votes).__name__})")
    by_item: dict[str, list[str]] = {}
    for n, vote in enumerate(_as_list(votes)):
        if not isinstance(vote, dict):
            notes.append(f"vote {n + 1} is not an object (got {type(vote).__name__})")
            continue
        item = str(vote.get("item_id"))
        if item not in listed:
            notes.append(f"vote on {item}, which is not in items")
            continue
        outcome, note = derive_outcome(vote)
        by_item.setdefault(item, []).append(outcome)
        if note:
            notes.append(f"{vote.get('item_id')}: {note}")
    for item, found in by_item.items():
        if len(set(found)) > 1:
            notes.append(f"{item}: {len(found)} votes disagree ({', '.join(found)})")
            outcomes[item] = "unclear"
        else:
            outcomes[item] = found[0]
    return outcomes, notes


def check_summary(data: dict[str, Any], outcomes: dict[str, str]) -> list[str]:
    """Problems with the required summary: missing parts, or an outcome that contradicts the derived one (G13).

    Only what the summary lists in ``stated_outcomes`` can be compared; the free text is not parsed. An outcome word
    outside OUTCOMES (after synonyms) is its own problem, not a contradiction."""
    problems = []
    summary = data.get("summary")
    if not isinstance(summary, dict):
        return ["summary is required (title and text)"]
    if (
        not str(summary.get("title") or "").strip()
        or not str(summary.get("text") or "").strip()
    ):
        problems.append("summary is required (title and text)")
    claims = summary.get("stated_outcomes")
    if claims is not None and not isinstance(claims, list):
        problems.append("summary.stated_outcomes is not a list")
        claims = []
    for claim in claims or []:
        if not isinstance(claim, dict):
            continue
        item = str(claim.get("item_id"))
        stated = canonical_outcome(claim.get("outcome"))
        derived = outcomes.get(item)
        if derived is None:
            problems.append(f"summary states an outcome for unknown item {item}")
        elif stated is None:
            problems.append(
                f"summary gives {item} the outcome {claim.get('outcome')!r}, not one of {OUTCOMES}"
            )
        elif derived != "unclear" and stated != "unclear" and stated != derived:
            problems.append(f"summary says {item} {stated!r}, votes give {derived!r}")
    return problems


@dataclass
class Pass2Check:
    """What the code checks found in one answer."""

    parsed: bool
    data: dict[str, Any] = field(default_factory=dict)
    sides_kept: list[dict[str, Any]] = field(default_factory=list)
    sides_dropped: list[dict[str, Any]] = field(default_factory=list)
    outcomes: dict[str, str] = field(default_factory=dict)
    #: Problems with the votes: a result that contradicts its tally, a vote on an unlisted item, votes that aren't a
    #: list, a vote that isn't an object, or two votes on one item that disagree. Each escalates.
    outcome_notes: list[str] = field(default_factory=list)
    summary_problems: list[str] = field(default_factory=list)
    parse_error: str | None = None
    #: True when the reply was text with no usable JSON in it (not a transport failure, not a wrong shape).
    unparseable: bool = False

    @property
    def quoted_dropped(self) -> list[dict[str, Any]]:
        """Dropped sides that needed a quote (for, against, asked_question): the ones the quote check is about."""
        return [s for s in self.sides_dropped if s.get("side") in QUOTED_SIDES]

    @property
    def dropped_share(self) -> float:
        """Share of quoted sides that failed the quote check; invalid side values and unquoted sides don't count."""
        kept = sum(1 for s in self.sides_kept if s.get("side") in QUOTED_SIDES)
        total = kept + len(self.quoted_dropped)
        return len(self.quoted_dropped) / total if total else 0.0

    def needs_escalation(self) -> list[str]:
        """Reasons to re-run on Sonnet; empty when the answer is usable."""
        if not self.parsed:
            return [f"reply is not usable JSON: {self.parse_error}"]
        reasons = list(self.outcome_notes) + list(self.summary_problems)
        if self.dropped_share > MAX_DROPPED_SHARE:
            reasons.append(
                f"{len(self.quoted_dropped)} of the quoted sides failed the quote check ({self.dropped_share:.0%})"
            )
        return reasons


def check_answer(
    text: str, turns: Sequence[NumberedTurn], slugs: set[str]
) -> Pass2Check:
    try:
        data = parse_json_reply(text)
    except ValueError as err:  # json.JSONDecodeError is a ValueError
        return Pass2Check(parsed=False, parse_error=str(err), unparseable=True)
    try:
        kept, dropped = check_sides(data, turns, slugs)
        outcomes, notes = derive_outcomes(data)
        summary_problems = check_summary(data, outcomes)
    except (
        TypeError,
        AttributeError,
        KeyError,
    ) as err:  # a JSON object of the wrong shape
        return Pass2Check(
            parsed=False, data=data, parse_error=f"reply has the wrong shape: {err}"
        )
    return Pass2Check(
        parsed=True,
        data=data,
        sides_kept=kept,
        sides_dropped=dropped,
        outcomes=outcomes,
        outcome_notes=notes,
        summary_problems=summary_problems,
    )


def price_row(model: str, mode: str = "interactive") -> dict[str, Any]:
    """The sourced price row for ``model`` from ``llm/usage/prices.yaml``, the one place prices live.

    These are the rates for prompts up to 100k tokens; ``run_analyze`` refuses longer prompts. Raises when the model
    has no sourced price: a paid run never guesses one."""
    from llm.usage.prices import load_prices, model_price

    price = model_price(model, mode, load_prices())
    if price is None:
        raise RuntimeError(f"prices.yaml has no sourced {mode} price for {model}")
    return price


def rates(model: str, mode: str = "interactive") -> tuple[float, float]:
    """(input, output) USD per 1M tokens for ``model``."""
    price = price_row(model, mode)
    return float(price["input_usd_per_1m"]), float(price["output_usd_per_1m"])


def cache_rates(model: str, mode: str = "interactive") -> tuple[float, float]:
    """(cache read, cache write) USD per 1M tokens. A rate missing from prices.yaml errs high: a read is priced at the
    plain input rate, a write at twice it (the dearest cache lifetime)."""
    price = price_row(model, mode)
    plain = float(price["input_usd_per_1m"])
    read = price.get("cached_input_usd_per_1m")
    write = price.get("cache_write_usd_per_1m")
    return (
        float(read) if read is not None else plain,
        float(write) if write is not None else 2 * plain,
    )


def estimate_usd(
    model: str,
    input_tokens: int,
    mode: str = "interactive",
    output_tokens: int = MAX_OUTPUT_TOKENS,
    cache_write_tokens: int = 0,
) -> float:
    """The most one call can cost: every input token at the input rate, the output at its cap, and
    ``cache_write_tokens`` of the input (the cached prefix, at most) at the cache-write rate instead of the input
    rate, as if no read ever hit. A cache read costs less than either, so this stays an upper bound."""
    rate_in, rate_out = rates(model, mode)
    _, rate_write = cache_rates(model, mode)
    written = min(max(int(cache_write_tokens), 0), input_tokens)
    return round(
        (input_tokens - written) * rate_in / 1e6
        + written * max(rate_write, rate_in) / 1e6
        + output_tokens * rate_out / 1e6,
        5,
    )


def cost_usd(model: str, usage: Any, mode: str = "interactive") -> float | None:
    """Cost of a finished call from its usage: plain input at the input rate, cache reads and cache writes at their
    own rates from prices.yaml, output (thinking included) at the output rate. ``None`` when the usage is incomplete.

    ``usage.input_token_count`` is all input; ``cached_input_token_count`` the cache reads and
    ``cache_write_token_count`` (a ``ClaudeUsage``) the writes, both inside that total."""
    if (
        usage is None
        or usage.input_token_count is None
        or usage.output_token_count is None
    ):
        return None
    rate_in, rate_out = rates(model, mode)
    rate_read, rate_write = cache_rates(model, mode)
    read = int(getattr(usage, "cached_input_token_count", None) or 0)
    write = int(getattr(usage, "cache_write_token_count", None) or 0)
    plain = max(usage.input_token_count - read - write, 0)
    return round(
        plain * rate_in / 1e6
        + read * rate_read / 1e6
        + write * rate_write / 1e6
        + usage.output_token_count * rate_out / 1e6,
        5,
    )


# --- What to do after an attempt (#3097) ------------------------------------------------------------------------
#
# The interactive run (``audio_extract analyze``) and the batch run (``analyze-batch``) both ask :func:`next_action`
# after every attempt, so they follow one rule.

#: Why an attempt is worth repeating on the same model: the call, not the model's reading, failed.
RETRY_NETWORK = "network"
RETRY_EMPTY = "empty reply"
RETRY_UNPARSEABLE = "unparseable reply"
#: Retries of one model per meeting. Each is counted at its worst case under the cap.
RETRIES_PER_MODEL = 1


def retry_reason(check: Pass2Check, *, transport_error: bool, empty: bool = False) -> str | None:
    """Why the attempt should be repeated on the same model, or ``None``.

    A dropped connection, a timeout or an error event mid-stream (``transport_error``), an empty reply, and a reply
    with no JSON in it. A refusal, a cut-off answer, a wrong shape and every content-check failure are not: those go
    to :func:`next_action`'s escalation rule."""
    if transport_error:
        return RETRY_NETWORK
    if empty:
        return RETRY_EMPTY
    if check.unparseable:
        return RETRY_UNPARSEABLE
    return None


def next_action(
    attempts: Sequence[dict[str, Any]], *, no_escalate: bool = False
) -> tuple[str, str | None]:
    """``("done" | "retry" | "escalate" | "stop", model)`` after the attempts so far (oldest first).

    Each attempt has ``model``, ``check`` (a :class:`Pass2Check`), ``retry_reason`` and ``api_error``.

    - an API error that no retry can fix (credit, auth, a refused status already retried): stop;
    - a transport failure or an unparseable reply: retry the same model once (``RETRIES_PER_MODEL``); if the retry
      fails the same way, stop (a rerun is the operator's call, Sonnet would not fix a dead connection);
    - a parsed reply that fails a content check: escalate to Sonnet once, unless the model already is Sonnet or
      ``no_escalate``; a Sonnet reply that still fails ends the run ("done", its checks say so);
    - otherwise done."""
    last = attempts[-1]
    model = last["model"]
    reason = last.get("retry_reason")
    if reason:
        tried = sum(1 for a in attempts if a["model"] == model and a.get("retry_reason"))
        return ("retry", model) if tried <= RETRIES_PER_MODEL else ("stop", None)
    if last.get("api_error"):
        return "stop", None
    if last["check"].needs_escalation() and not no_escalate and model != ESCALATION_MODEL:
        return "escalate", ESCALATION_MODEL
    return "done", None


def attempt_rows(attempts: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The ``attempts`` list of a Pass 2 report.

    ``kind`` is first, retry (same model, after a transport failure or an unparseable reply) or escalation (Sonnet,
    after a content failure). ``escalation_reasons`` is why this attempt was run when it is an escalation (the failed
    checks of the attempt before it), else the attempt's own failed checks; it is always filled for a Sonnet escalation
    (#3097: 8 of 17 used to be blank). ``problems`` is the attempt's own failed checks."""
    rows = []
    for i, a in enumerate(attempts):
        own = a["check"].needs_escalation()
        kind = "first"
        why = own
        if i:
            prev = attempts[i - 1]
            if prev["model"] == a["model"]:
                kind = "retry"
            else:
                kind = "escalation"
                why = prev["check"].needs_escalation() or prev.get("recorded_reasons") or [
                    f"retry of {prev['model']}: {prev.get('retry_reason') or 'no reason recorded'}"
                ]
        rows.append(
            {
                "model": a["model"],
                "kind": kind,
                "error": a["error"],
                "cost_usd": a["cost_usd"],
                "cost_estimated": a.get("cost_estimated", False),
                "reply_file": a["reply_file"],
                "retry_reason": a.get("retry_reason"),
                "problems": own,
                "escalation_reasons": why,
                "cache_read_tokens": a.get("cache_read_tokens"),
                "cache_write_tokens": a.get("cache_write_tokens"),
            }
        )
    return rows


# --- Sides pass: read the sides in windows, check recall (#3255) -------------------------------------------------
#
# One call over a whole long hearing lists only a few of the residents who spoke (video u2u5LVKGJPk: 39 residents on
# data centers, 6 sides, the quote check dropped none). The sides pass reads the stored Pass 1 transcript again in
# windows of about 20k tokens, split at turn boundaries, with the sub-question list as the cached system prefix, and
# merges what each window returns. Items, votes and the summary are not read again: they are carried over from the
# previous report. The recall check compares residents whose turns mention a topic's keywords with residents who got
# any side entry; below ``MIN_SIDES_RECALL`` the meeting fails and takes the failed-check route (Sonnet).

#: The report's ``prompt_version`` after a sides pass. v1 reports are not touched; the report file is
#: ``pass2-v4-<stamp>-report.json``, which ``llm.claude.load_pass2`` already globs (``pass2-*``).
#: v4 (#3581): each quoted side may carry ``reason_words``, the speaker's own words that give the reason.
SIDES_PROMPT_VERSION = "pass2-v4"
#: Sides reports of every version, newest last, for the steps that read a meeting's latest sides report.
SIDES_REPORT_VERSIONS = ("pass2-v3", SIDES_PROMPT_VERSION)
#: Longest ``reason_words`` kept, in words (the same cap as a quote).
REASON_WORDS_MAX = 30
WINDOW_TOKENS = 20_000
#: Tokens per character of a rendered transcript, measured on the 10 AL meetings (99,277 tokens for 246,756 characters
#: is 2.49 characters a token). Rounded down, so a window is never more than its target.
CHARS_PER_TOKEN = 2.5
#: Output cap per window, thinking included. A window of ~20k tokens has at most a few dozen speakers.
SIDES_MAX_OUTPUT_TOKENS = 8_000
MIN_SIDES_RECALL = 0.8
PUBLIC_ROLE = "public"
#: Clearest side wins when one speaker is read in several windows.
SIDE_RANK = {"for": 3, "against": 3, "asked_question": 3, "unclear": 2, "no_side": 1}


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def window_turns(
    turns: Sequence[NumberedTurn], max_tokens: int = WINDOW_TOKENS
) -> list[list[NumberedTurn]]:
    """Split the turns, in order, into windows of at most ``max_tokens`` (estimated) at turn boundaries.

    A turn longer than a window is a window of its own: a turn is never cut."""
    windows: list[list[NumberedTurn]] = []
    current: list[NumberedTurn] = []
    used = 0
    for turn in turns:
        cost = estimate_tokens(render_transcript([turn])) + 1
        if current and used + cost > max_tokens:
            windows.append(current)
            current, used = [], 0
        current.append(turn)
        used += cost
    if current:
        windows.append(current)
    return windows


def build_sides_system(subquestions: Sequence[tuple[str, str, str]]) -> str:
    """The fixed instructions of a sides window: the same for every window and meeting, so the API can cache them."""
    from llm.gemini.audio_extract import INDIRECT_OPPOSITION_RULE, side_labels

    questions = "\n".join(
        f'- {slug} [{topic}]: "for" means for: {verb} (side names: {" / ".join(side_labels(slug))})'
        for topic, slug, verb in subquestions
    )
    return f"""You read one window of the transcript of a public local government meeting, to record the sides speakers
took. Each line is one speaker turn with a turn id, a time, a speaker label, a role and a name if one was heard. You see
only the turns of this window; other windows are read separately.

Sub-questions (each has a fixed direction; "for" always means for the phrase):
{questions}

Rules:
- Use only what the transcript says. Never guess a name, a role or a side.
- Give an entry for EVERY speaker in this window who speaks to one of the sub-questions above: every resident (role
  public) who comes to the microphone about the topic, and every official or staff member who takes a side. Do not
  stop at the clearest speakers. A long hearing has dozens; list them all.
- One entry per speaker and sub-question. side is for, against, asked_question, no_side or unclear. A speaker who spoke
  on the topic but states no position on that sub-question gets no_side; one whose position is mixed or can't be told
  gets unclear. There is no "neutral".
- {INDIRECT_OPPOSITION_RULE}
- For for, against and asked_question, quote is REQUIRED: copy 5 to 30 consecutive words exactly as they appear in that
  speaker's turn. For every side, turn_id is the id of one of that speaker's turns and speaker_label is the label shown
  on it.
- When the speaker says why they take their side, choose a quote that gives the reason, not only the words that state
  the position ("I support the moratorium"). Also copy the words that give the reason, 5 to 30 consecutive words
  exactly as they appear in the same turn, into reason_words. When the speaker gives no reason, reason_words is null.
  Never write a reason the speaker did not say, and never sum it up in your own words.
- Sub-questions are read only from the list above. Skip speakers who talk about something else.
- Never infer a health condition, religion, immigration status or other sensitive trait. If a speaker describes their
  own illness or personal case, or may be a minor or a student, list the turn_id in flags with the reason. Flag a turn
  even if you also take no side from it.

Return ONLY one JSON object, no markdown fences, with exactly these keys:
{{
 "sides": [{{"proposition_slug": str, "speaker_label": str, "side": str, "turn_id": str, "quote": str,
   "reason_words": str|null}}],
 "flags": [{{"turn_id": str, "reason": "possible_minor"|"student"|"individual_case"}}]
}}"""


def build_sides_system_blocks(subquestions: Sequence[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """:func:`build_sides_system` as one block marked ``cache_control``: the cached prefix of every window."""
    return [
        {
            "type": "text",
            "text": build_sides_system(subquestions),
            "cache_control": {"type": "ephemeral"},
        }
    ]


def build_sides_user(*, video_id: str, number: int, count: int, window: Sequence[NumberedTurn]) -> str:
    return (
        f"Meeting {video_id}. Window {number} of {count}: turns {window[0].turn_id} to {window[-1].turn_id}.\n\n"
        f"Transcript:\n{render_transcript(window)}"
    )


def check_sides_answer(text: str, turns: Sequence[NumberedTurn], slugs: set[str]) -> Pass2Check:
    """The code checks of one sides window: JSON with a ``sides`` list, then the quote check on every side.

    There is no summary or vote in a sides reply, so none of those checks run."""
    try:
        data = parse_json_reply(text)
    except ValueError as err:
        return Pass2Check(parsed=False, parse_error=str(err), unparseable=True)
    if not isinstance(data.get("sides"), list):
        return Pass2Check(parsed=False, data=data, parse_error="reply has no 'sides' list")
    if data.get("flags") is not None and not isinstance(data.get("flags"), list):
        return Pass2Check(parsed=False, data=data, parse_error="'flags' is not a list")
    kept, dropped = check_sides(data, turns, slugs)
    return Pass2Check(parsed=True, data=data, sides_kept=kept, sides_dropped=dropped)


def merge_sides(kept: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """One side per speaker and sub-question. A speaker read in several windows keeps the clearest entry: for, against
    and asked_question over unclear over no_side; between equals the first stays. A flag on any of the entries stays
    on the one kept."""
    best: dict[tuple[Any, Any], dict[str, Any]] = {}
    flagged: dict[tuple[Any, Any], str] = {}
    for side in kept:
        key = (side.get("speaker_label"), side.get("proposition_slug"))
        if side.get("flagged"):
            flagged.setdefault(key, side["flagged"])
        current = best.get(key)
        if current is None or SIDE_RANK.get(side.get("side"), 0) > SIDE_RANK.get(current.get("side"), 0):
            best[key] = side
    return [{**side, "flagged": flagged[key]} if key in flagged else side for key, side in best.items()]


def _repo_root() -> Path:
    return Path(os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5]))


@lru_cache(maxsize=1)
def topic_phrases() -> dict[str, tuple[str, ...]]:
    """Topic slug -> its keyword phrases, for the Tier 1 topics, from ``dbt_project/seeds/curated_topics.csv`` (the
    keywords the site's topic links use)."""
    from llm.gemini.audio_extract import TIER1_TOPICS

    path = _repo_root() / "dbt_project" / "seeds" / "curated_topics.csv"
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as err:
        raise RuntimeError(f"no topic keywords, so no recall check: {err}") from err
    return {
        r["query_id"]: tuple(p for p in (r.get("keywords") or "").split("|") if p.strip())
        for r in rows
        if r.get("query_id") in TIER1_TOPICS
    }


def topic_regex(phrases: dict[str, tuple[str, ...]] | None = None) -> re.Pattern[str] | None:
    """One word-start regex over every Tier 1 topic's phrases (the gate's matcher, ``topic_gate.phrase_regex``)."""
    from llm.gemini.topic_gate import phrase_regex

    found = topic_phrases() if phrases is None else phrases
    return phrase_regex(p for group in found.values() for p in group)


def sides_recall(
    turns: Sequence[NumberedTurn], sides: Sequence[dict[str, Any]], rx: re.Pattern[str] | None
) -> dict[str, Any]:
    """The recall check: residents (role public) whose turns mention a topic keyword, against the residents given any
    side entry (any side value, no_side and unclear included).

    ``topic_speakers`` counts the first, ``side_speakers`` those of them with an entry, ``sides_recall`` is their ratio
    (1.0 when no resident mentioned a keyword) and ``sides_missing`` names the rest. Speakers are the transcript's
    speaker labels, which are per slice, so a person who returns in another slice is counted twice."""
    topic = (
        {t.speaker for t in turns if t.role.strip().lower() == PUBLIC_ROLE and rx.search(t.text)}
        if rx is not None
        else set()
    )
    with_side = {str(s.get("speaker_label")) for s in sides if s.get("speaker_label")}
    covered = topic & with_side
    return {
        "sides_recall": round(len(covered) / len(topic), 4) if topic else 1.0,
        "topic_speakers": len(topic),
        "side_speakers": len(covered),
        "sides_missing": sorted(topic - with_side),
    }


@dataclass
class SidesRead:
    """One model's read of every window: what it returned, merged and checked, and what it cost."""

    model: str
    windows: int = 0
    attempts: list[dict[str, Any]] = field(default_factory=list)
    failed_windows: list[int] = field(default_factory=list)
    api_error: str | None = None
    raw_sides: list[Any] = field(default_factory=list)
    flags: list[Any] = field(default_factory=list)

    @property
    def cost_usd(self) -> float:
        return round(sum(a.get("cost_usd") or 0 for a in self.attempts), 5)


def read_windows(
    model: str,
    windows: Sequence[Sequence[NumberedTurn]],
    turns: Sequence[NumberedTurn],
    slugs: set[str],
    *,
    video_id: str,
    system: list[dict[str, Any]],
    ask: Callable[..., dict[str, Any]],
    reply_stem: Callable[[str, int, int], Path],
    prefix_tokens: int = 0,
) -> SidesRead:
    """Read each window on ``model``, in order. ``ask`` makes one call and returns the attempt dict that
    ``audio_extract._claude_attempt`` returns (``text``, ``error``, ``api_error``, ``retry_reason``, ``cost_usd``).

    A transport failure, an empty reply or a reply with no JSON is repeated once (``RETRIES_PER_MODEL``). An API error
    stops the read at once: the windows after it are not sent. A window whose answer still fails is in
    ``failed_windows``; the others are kept."""
    read = SidesRead(model=model, windows=len(windows))
    for number, window in enumerate(windows, start=1):
        user = build_sides_user(video_id=video_id, number=number, count=len(windows), window=window)
        tokens = estimate_tokens(user) + prefix_tokens
        check = Pass2Check(parsed=False, parse_error="not read")
        for retry in range(RETRIES_PER_MODEL + 1):
            attempt = ask(model, system, user, reply_stem(model, number, retry), tokens, prefix_tokens)
            check = (
                Pass2Check(parsed=False, parse_error=attempt["error"])
                if attempt.get("error")
                else check_sides_answer(attempt.get("text") or "", turns, slugs)
            )
            read.attempts.append({**attempt, "model": model, "window": number, "turns": len(window), "retry": retry, "check": check})
            if attempt.get("api_error"):
                read.api_error = attempt["api_error"]
                break
            if not (attempt.get("retry_reason") or (RETRY_UNPARSEABLE if check.unparseable else None)):
                break
        if read.api_error:
            read.failed_windows.extend(range(number, len(windows) + 1))
            break
        if not check.parsed:
            read.failed_windows.append(number)
            logger.warning("window {}/{} on {} failed: {}", number, len(windows), model, check.parse_error)
            continue
        read.raw_sides.extend(check.data.get("sides") or [])
        read.flags.extend(check.data.get("flags") or [])
        logger.info(
            "window {}/{} on {}: {} sides ({} kept, {} dropped)",
            number, len(windows), model, len(check.data.get("sides") or []), len(check.sides_kept), len(check.sides_dropped),
        )
    return read


@dataclass
class SidesResult:
    """The merged, checked sides of one read, with the recall check."""

    check: Pass2Check
    recall: dict[str, Any]
    problems: list[str]


def assess_sides(
    read: SidesRead,
    turns: Sequence[NumberedTurn],
    slugs: set[str],
    rx: re.Pattern[str] | None,
    prior_flags: Sequence[Any] = (),
) -> SidesResult:
    """Merge every window's sides, run the quote check once over all of them, and check recall.

    The quote check runs on the combined answer so that a turn flagged in one window (a minor, an individual case)
    flags the same speaker's sides from every other window, and the flags of the earlier full read count too.
    ``problems`` is empty when the read is usable: every window answered, at most ``MAX_DROPPED_SHARE`` of the quoted
    sides failed the quote check, and recall is at least ``MIN_SIDES_RECALL``."""
    data = {"sides": read.raw_sides, "flags": [*prior_flags, *read.flags]}
    kept, dropped = check_sides(data, turns, slugs)
    merged = merge_sides(kept)
    check = Pass2Check(parsed=True, data=data, sides_kept=merged, sides_dropped=dropped)
    recall = sides_recall(turns, merged, rx)
    problems = []
    if read.api_error:
        problems.append(f"API error: {read.api_error}")
    if read.failed_windows:
        problems.append(f"windows {read.failed_windows} of {read.windows} were not read")
    problems.extend(check.needs_escalation())
    if recall["sides_recall"] < MIN_SIDES_RECALL:
        problems.append(
            f"sides recall {recall['sides_recall']:.0%} is under {MIN_SIDES_RECALL:.0%}: "
            f"{recall['side_speakers']} of {recall['topic_speakers']} residents who mentioned a topic got a side"
        )
    return SidesResult(check=check, recall=recall, problems=problems)


def sides_cost_bound(
    model: str, window_tokens: Sequence[int], prefix_tokens: int, *, escalate: bool, mode: str = "interactive"
) -> float:
    """The most a sides pass can cost: each window and one retry of it on ``model`` at the output cap, with the
    cached prefix priced as a cache write; plus the same on Sonnet when ``escalate`` and ``model`` isn't Sonnet."""

    def one(m: str) -> float:
        return sum(
            (1 + RETRIES_PER_MODEL)
            * estimate_usd(m, t, mode, output_tokens=SIDES_MAX_OUTPUT_TOKENS, cache_write_tokens=prefix_tokens)
            for t in window_tokens
        )

    total = one(model)
    if escalate and model != ESCALATION_MODEL:
        total += one(ESCALATION_MODEL)
    return round(total, 5)


def _stamp(path: Path) -> str:
    m = re.search(r"-(\d{8}T\d{6}Z)(?:-[^/]*)?\.(?:txt|json)$", path.name)
    return m.group(1) if m else path.name


def stored_inputs(video_dir: Path) -> tuple[Path, Path, dict[str, Any]]:
    """(transcript, previous report path, previous report) for a meeting's cache folder.

    The previous report is the newest ``pass2-*-report.json``. Its transcript is the file of that name in this folder
    (the report may have been written on another checkout, so only the file name is used); when that file is gone, the
    newest ``transcribe-*-snapped.txt`` or ``transcribe-*.txt``. Raises ``FileNotFoundError`` with what is missing."""
    reports = sorted(video_dir.glob("pass2-*-report.json"), key=_stamp)
    if not reports:
        raise FileNotFoundError(f"{video_dir}: no pass2-*-report.json to carry items and votes from")
    previous = reports[-1]
    report = json.loads(previous.read_text(encoding="utf-8"))
    named = video_dir / Path(str(report.get("transcript") or "")).name
    if named.is_file():
        return named, previous, report
    for pattern in ("transcribe-*-snapped.txt", "transcribe-*.txt"):
        found = sorted(video_dir.glob(pattern), key=_stamp)
        if found:
            return found[-1], previous, report
    raise FileNotFoundError(f"{video_dir}: no stored Pass 1 transcript")


def sides_report(
    previous: dict[str, Any],
    *,
    previous_path: Path,
    transcript: Path,
    n_turns: int,
    reads: Sequence[SidesRead],
    result: SidesResult,
    prompt_tokens: int,
    escalated_because: Sequence[str] = (),
) -> dict[str, Any]:
    """A new Pass 2 report: items, votes, summary and meeting from ``previous``, the sides from this pass.

    ``cost_usd`` is what this pass cost (the earlier report records its own); ``model_used`` is the last model read.
    ``passed`` needs the earlier report's problems to be empty too: a sides pass never clears a failed vote check."""
    final = reads[-1]
    attempts = [
        {
            "model": a["model"],
            "window": a["window"],
            "turns": a["turns"],
            "kind": "retry" if a["retry"] else ("escalation" if a["model"] != reads[0].model else "first"),
            "error": a.get("error"),
            "cost_usd": a.get("cost_usd"),
            "cost_estimated": a.get("cost_estimated", False),
            "reply_file": a.get("reply_file"),
            "cache_read_tokens": a.get("cache_read_tokens"),
            "cache_write_tokens": a.get("cache_write_tokens"),
        }
        for read in reads
        for a in read.attempts
    ]
    old_flags = [f for f in (previous.get("flags") or []) if isinstance(f, dict)]
    seen = {str(f.get("turn_id")) for f in old_flags}
    flags = old_flags + [
        f for f in final.flags if isinstance(f, dict) and str(f.get("turn_id")) not in seen
    ]
    problems = [*(previous.get("problems") or []), *result.problems]
    return {
        **previous,
        "prompt_version": SIDES_PROMPT_VERSION,
        "transcript": str(transcript),
        "turns": n_turns,
        "prompt_tokens": prompt_tokens,
        "sides_from": str(previous_path),
        "sides_windows": final.windows,
        "sides_window_tokens": WINDOW_TOKENS,
        "attempts": attempts,
        "escalation_reasons": list(escalated_because),
        "cost_usd": round(sum(r.cost_usd for r in reads), 5),
        "model_used": final.model,
        "passed": not problems,
        "problems": problems,
        "sides_kept": result.check.sides_kept,
        "sides_dropped": result.check.sides_dropped,
        "flags": flags,
        **result.recall,
    }


def residents_with_side(report: dict[str, Any]) -> int:
    """Distinct residents (role public) who took a side (for, against or asked_question) in a Pass 2 report's kept
    sides; no_side and unclear entries don't count, so a windowed read is compared fairly with a full read."""
    return len(
        {
            str(e.get("speaker_label"))
            for e in report.get("sides_kept") or []
            if isinstance(e, dict) and e.get("role") == "public" and e.get("side") in ("for", "against", "asked_question")
        }
    )


def keep_short_recall(report: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    """#3266: pass a sides read whose ONLY problem is recall under ``MIN_SIDES_RECALL`` when it gives more residents a
    side than the read it replaces. Every side in it passed the quote check, so loading it adds checked quotes and
    loses none; keeping the older read would serve fewer. The report says so in ``recall_short`` and ``notes``. Any
    other problem (an API error, unread windows, too many dropped quotes) still fails it. Returns the report, changed
    in place when it is kept."""
    problems = list(report.get("problems") or [])
    if not problems or not all(str(p).startswith("sides recall ") for p in problems):
        return report
    new, old = residents_with_side(report), residents_with_side(previous)
    if new <= old:
        return report
    report["passed"] = True
    report["problems"] = []
    report["recall_short"] = True
    report["notes"] = [
        *(report.get("notes") or []),
        f"{problems[-1]}; kept because it gives {new} residents a side against {old} in the read it replaces",
    ]
    return report


def run_sides(
    ns: argparse.Namespace, *, ask: Callable[..., dict[str, Any]] | None = None, audio_root: Path | None = None
) -> int:
    """``sides``: re-read the sides of a meeting from its stored Pass 1 transcript and write a new report.

    Exit codes follow ``audio_extract analyze``: 0 passed, 1 paid and the final read failed the checks, 2 nothing was
    sent (no stored files, over the cap), 3 an API error stopped the run after it began. ``ask`` is the call to the
    model (tests give a fake); by default one call through ``audio_extract._claude_attempt``."""
    from llm.gemini import audio_extract as ae

    root = audio_root or ae._audio_root()
    video_dir = root / ns.video_id
    try:
        transcript, previous_path, previous = stored_inputs(video_dir)
        if ns.transcript:
            transcript = Path(ns.transcript)
    except (FileNotFoundError, ValueError) as err:
        logger.error("Not sent: {}", err)
        return 2
    turns = number_turns(ae.parse_turns(transcript.read_text(encoding="utf-8")))
    if not turns:
        logger.error("No 'abs_sec | speaker | role | name | text' turns in {}", transcript)
        return 2
    subqs = ae.tier1_subquestions()
    slugs = {slug for _, slug, _ in subqs}
    system = build_sides_system_blocks(subqs)
    prefix = estimate_tokens(system[0]["text"])
    windows = window_turns(turns, ns.window_tokens)
    window_tokens = [
        estimate_tokens(build_sides_user(video_id=ns.video_id, number=i, count=len(windows), window=w)) + prefix
        for i, w in enumerate(windows, start=1)
    ]
    worst = sides_cost_bound(ns.model, window_tokens, prefix, escalate=not ns.no_escalate)
    logger.info(
        "{}: {} turns in {} windows of about {:,} tokens ({:,} prompt tokens in all); worst case ${:.4f} (cap ${:.2f})",
        ns.video_id, len(turns), len(windows), ns.window_tokens, sum(window_tokens), worst, ns.cap_usd,
    )
    if worst > ns.cap_usd:
        logger.error("Worst-case estimate is over the cap; not sending")
        return 2
    rx = topic_regex()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    held: list[Any] = []
    if ask is None:
        import anthropic

        client = anthropic.Anthropic(max_retries=0)

        def ask(model, system_blocks, user_text, reply, tokens, prefix_tokens):
            pending = ae.PendingRequests(
                reply.with_name(reply.name.replace("-reply.txt", "-pending.json")),
                estimate_usd(
                    model, tokens, output_tokens=SIDES_MAX_OUTPUT_TOKENS, cache_write_tokens=prefix_tokens
                ),
            )
            held.append(pending)
            return ae._claude_attempt(
                client, model, system_blocks, user_text, [], set(), ns, reply, tokens, pending, prefix_tokens
            )

    def reply_stem(model: str, number: int, retry: int) -> Path:
        tag = f"-retry{retry}" if retry else ""
        return video_dir / f"{SIDES_PROMPT_VERSION}-{stamp}-{model}-w{number}{tag}-reply.txt"

    def read(model: str) -> SidesRead:
        return read_windows(
            model, windows, turns, slugs, video_id=ns.video_id, system=system, ask=ask,
            reply_stem=reply_stem, prefix_tokens=prefix,
        )

    prior_flags = previous.get("flags") or []
    reads = [read(ns.model)]
    result = assess_sides(reads[0], turns, slugs, rx, prior_flags)
    escalated: list[str] = []
    if result.problems and not reads[0].api_error and not ns.no_escalate and ns.model != ESCALATION_MODEL:
        escalated = result.problems
        logger.warning("{} failed the checks ({}); re-reading on {}", ns.model, "; ".join(escalated), ESCALATION_MODEL)
        reads.append(read(ESCALATION_MODEL))
        result = assess_sides(reads[-1], turns, slugs, rx, prior_flags)
    report = sides_report(
        previous,
        previous_path=previous_path,
        transcript=transcript,
        n_turns=len(turns),
        reads=reads,
        result=result,
        prompt_tokens=sum(window_tokens),
        escalated_because=escalated,
    )
    keep_short_recall(report, previous)
    path = video_dir / f"{SIDES_PROMPT_VERSION}-{stamp}-report.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    for pending in held:
        pending.clear()
    ns.result = report
    print(
        json.dumps(
            {
                "video_id": ns.video_id,
                "windows": len(windows),
                "cost_usd": report["cost_usd"],
                "model_used": report["model_used"],
                "passed": report["passed"],
                "problems": report["problems"],
                "sides_kept": len(result.check.sides_kept),
                "sides_dropped": len(result.check.sides_dropped),
                "sides_recall": report["sides_recall"],
                "topic_speakers": report["topic_speakers"],
                "side_speakers": report["side_speakers"],
                "report": str(path),
            },
            indent=1,
        )
    )
    api_error = reads[-1].api_error
    if api_error:
        paid = report["cost_usd"] > 0
        logger.error("Stopped on an API error ({}): {}", "after a paid call" if paid else "nothing billed", api_error)
        return 3 if paid else 2
    if report["problems"]:
        logger.warning("Sides pass failed the checks: {}", report["problems"])
        return 1
    logger.success("Sides pass on {} for ${}: recall {:.0%}", report["model_used"], report["cost_usd"], report["sides_recall"])
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m llm.claude.meeting_pass2", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser(
        "sides",
        help="re-read the sides only, in windows, from the stored Pass 1 transcript; items and votes are carried over",
    )
    s.add_argument("--video-id", required=True)
    s.add_argument(
        "--from-stored",
        action="store_true",
        help="read data/cache/gemini_audio/<id>/: its newest Pass 2 report and that report's Pass 1 transcript",
    )
    s.add_argument("--transcript", help="read this Pass 1 transcript instead of the one the report names")
    s.add_argument("--model", default=DEFAULT_MODEL)
    s.add_argument("--effort", default="medium", choices=("low", "medium", "high"))
    s.add_argument("--window-tokens", type=int, default=WINDOW_TOKENS)
    s.add_argument("--no-escalate", action="store_true", help="never re-read on Sonnet")
    s.add_argument("--cap-usd", type=float, required=True, help="refuse to send when the worst case is over this")
    k = sub.add_parser(
        "keep-short",
        help="re-check a stored sides report under the #3266 rule (no model call): pass it when recall is the only "
        "problem and it gives more residents a side than the read it replaced",
    )
    k.add_argument("--video-id", required=True)
    ns = ap.parse_args(argv)
    if ns.cmd == "keep-short":
        return run_keep_short(ns)
    return run_sides(ns)


def run_keep_short(ns: argparse.Namespace, *, audio_root: Path | None = None) -> int:
    """``keep-short``: apply :func:`keep_short_recall` to a meeting's newest sides report, against the report it was
    read from (``sides_from``). Rewrites the report only when it changes. 0 kept or already passed, 1 still failed."""
    from llm.gemini import audio_extract as ae

    video_dir = (audio_root or ae._audio_root()) / ns.video_id
    reports = sorted(
        (p for v in SIDES_REPORT_VERSIONS for p in video_dir.glob(f"{v}-*-report.json")), key=_stamp
    )
    if not reports:
        logger.error("{}: no sides report ({})", video_dir, ", ".join(SIDES_REPORT_VERSIONS))
        return 1
    path = reports[-1]
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("passed"):
        logger.info("{} already passed", path.name)
        return 0
    source = video_dir / Path(str(report.get("sides_from") or "")).name
    if not source.is_file():
        logger.error("{}: the report it was read from ({}) is gone", path.name, source.name)
        return 1
    keep_short_recall(report, json.loads(source.read_text(encoding="utf-8")))
    if not report.get("passed"):
        logger.warning("{} still fails: {}", path.name, report.get("problems"))
        return 1
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    logger.success("{} kept: {}", path.name, report["notes"][-1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
