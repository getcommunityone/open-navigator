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

Full names stay in bronze and the cache; served data applies "First L." (AGENTS.md "Privacy and data ethics").
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

PROMPT_VERSION = "pass2-v1"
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
              "place_heard_turn": str|null, "is_public_meeting": bool}},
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


def quote_in_turn(quote: str, turn_text: str) -> bool:
    """True when the quote's words appear, whole and in order, in the turn ('acceptable' is not in 'unacceptable')."""
    q = normalize(quote)
    return bool(q) and f" {q} " in f" {normalize(turn_text)} "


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
    return bool(label) and label.rsplit(":", 1)[-1] == speaker.rsplit(":", 1)[-1]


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

    Also returns the problems, each of which escalates: a result that contradicts its tally; a vote on an item the
    answer doesn't list (it is left out of the outcomes, so a summary claim about it is caught as an unknown item);
    ``votes`` that isn't a list (a dict keyed by item, say: nothing in it is read); a vote that isn't an object; and two
    votes on one item whose outcomes differ (the item's outcome is then ``unclear``, never one of the two picked)."""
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
