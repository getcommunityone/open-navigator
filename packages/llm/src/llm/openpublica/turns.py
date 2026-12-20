"""Pass 1 turn files from OpenPublica's speaker-labelled transcripts (#3410), so the meeting-read batch never pays
Gemini to transcribe a meeting that already has a transcript with speakers.

``bronze.bronze_openpublica_transcript.raw -> 'segments'`` holds ``{"id", "start", "end", "text", "speaker": 5}``
segments; ``speaker_names`` maps a speaker number to ``{name, attribution{...}}``. This module:

1. merges consecutive segments of one speaker into a turn, labelled ``op:S<n>`` for the whole meeting;
2. gives each speaker a role by code rules first: an official (a name matched in ``gold.contact_official`` for the
   meeting's jurisdiction, or ``bronze_openpublica_comment_speaker.is_official``), a resident (a self-introduction
   with a residence), or the person the chair hands the floor to for public comment;
3. sends the speakers still unknown to one Haiku call per meeting (``claude-haiku-5-5``), cost counted against the cap;
4. writes ``<out-dir>/<video_id>/turns-openpublica-<stamp>.txt`` in the batch's ``abs_sec | speaker | role | name |
   text`` format (``llm.gemini.audio_extract.parse_turns``).

Names of anyone who isn't an official are shortened to "First L." (AGENTS.md, privacy). Nothing infers a person's
sensitive traits: roles are about what the person did in the meeting.

Run: ``python -m llm.openpublica.turns --meetings meetings.json --out-dir data/cache/gemini_audio``.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

HAIKU_MODEL = "claude-haiku-5-5"
ROLES = ("official", "staff", "public", "unknown")
#: Output cap of the one role call, and the lines of each label it sees.
ROLE_MAX_OUTPUT_TOKENS = (
    3000  # adaptive thinking is billed inside it; 600 returned an empty answer
)
ROLE_LINES_PER_LABEL = 6
ROLE_CHARS_PER_LINE = 280
SOURCE_NAME = "openpublica"
MAX_TURN_SECONDS = 90
MAX_TURN_CHARS = 1200
#: #3413: a meeting whose OpenPublica text runs below this many words a minute (over the span of its segments) is read
#: thin: the batch falls back to Gemini audio for it, or leaves it out without ``--allow-gemini``. PROVISIONAL: the
#: issue sets the floor at about 85% of the rate measured on meetings read by both sources; until that measurement is
#: in ``meeting-reading-tables.md`` this is a deliberately low floor that only catches clearly broken text.
#: ``--min-openpublica-wpm`` overrides it; 0 turns the check off.
MIN_WORDS_PER_MINUTE = 60.0
THIN_TEXT_REASON = "openpublica_text_thin"
#: #3413: a meeting whose OpenPublica segments span less than this share of its listed length (``minutes``) is read
#: short: captions that stop partway through miss items even when the text they hold is dense. Only the span's length
#: counts, not where it sits in the recording.
#: PROVISIONAL, like the words-a-minute floor: set low so a recording with a few minutes of silence at either end is
#: never caught. ``--min-openpublica-coverage`` overrides it; 0 turns the check off. A meeting with no listed length
#: is not checked, nor one whose length is a stand-in (``minutes_known: false`` in the batch entry).
MIN_COVERAGE = 0.75
SHORT_TEXT_REASON = "openpublica_text_short"


@dataclass(frozen=True)
class RawTurn:
    """Consecutive segments of one speaker."""

    start: int
    speaker: int
    text: str


@dataclass
class MeetingTurns:
    video_id: str
    turns: list[RawTurn]
    roles: dict[int, str]
    names: dict[int, str]
    role_basis: dict[int, str] = field(default_factory=dict)
    role_cost_usd: float = 0.0
    role_model_called: bool = False

    def label(self, speaker: int) -> str:
        return f"op:S{speaker}"

    def lines(self) -> list[str]:
        return [
            f"{t.start} | {self.label(t.speaker)} | {self.roles.get(t.speaker, 'unknown')} | "
            f"{self.names.get(t.speaker) or '-'} | {t.text}"
            for t in self.turns
        ]

    def role_mix(self) -> dict[str, int]:
        mix: dict[str, int] = {}
        for t in self.turns:
            r = self.roles.get(t.speaker, "unknown")
            mix[r] = mix.get(r, 0) + 1
        return mix


# --- segments -> turns ---------------------------------------------------------------------------------------


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("|", "/")).strip()


def merge_segments(segments: list[dict[str, Any]]) -> list[RawTurn]:
    """Merge consecutive segments of one speaker into turns, in time order. A segment with no speaker or no text is
    dropped; the turn starts at its first segment's second. A turn is capped at ``MAX_TURN_SECONDS`` and
    ``MAX_TURN_CHARS`` so Pass 2 still sees item boundaries inside a long stretch by one speaker."""
    ordered = sorted(
        (s for s in segments if s.get("speaker") is not None and _clean(s.get("text"))),
        key=lambda s: (float(s.get("start") or 0), int(s.get("id") or 0)),
    )
    turns: list[RawTurn] = []
    for seg in ordered:
        speaker = int(seg["speaker"])
        text = _clean(seg["text"])
        start = int(float(seg.get("start") or 0))
        last = turns[-1] if turns else None
        if (
            last
            and last.speaker == speaker
            and len(last.text) + len(text) < MAX_TURN_CHARS
            and start - last.start <= MAX_TURN_SECONDS
        ):
            turns[-1] = RawTurn(last.start, speaker, f"{last.text} {text}")
        else:
            turns.append(RawTurn(start, speaker, text))
    return turns


def words_per_minute(segments: Any) -> float | None:
    """#3413: words in a meeting's segments over the minutes they span (``words / (last end - first start) * 60``).

    Every segment with text counts, labelled or not: the question is how much of the meeting the text holds. A
    segment with no ``end`` ends at its ``start``. ``None`` when there is no text or no span to measure."""
    if not isinstance(segments, list):
        return None
    words = 0
    first: float | None = None
    last: float | None = None
    for s in segments:
        if not isinstance(s, dict):
            continue
        text = _clean(s.get("text"))
        if not text:
            continue
        try:
            start = float(s.get("start") or 0)
            end = float(s.get("end") if s.get("end") is not None else start)
        except (TypeError, ValueError):
            continue
        words += len(text.split())
        first = start if first is None else min(first, start)
        last = max(end, start) if last is None else max(last, end, start)
    if not words or first is None or last is None or last <= first:
        return None
    return words / (last - first) * 60


def segment_span_seconds(segments: Any) -> float | None:
    """#3413: seconds from the first text segment's start to the last one's end (``None`` when there is no span)."""
    if not isinstance(segments, list):
        return None
    first: float | None = None
    last: float | None = None
    for s in segments:
        if not isinstance(s, dict) or not _clean(s.get("text")):
            continue
        try:
            start = float(s.get("start") or 0)
            end = float(s.get("end") if s.get("end") is not None else start)
        except (TypeError, ValueError):
            continue
        first = start if first is None else min(first, start)
        last = max(end, start) if last is None else max(last, end, start)
    if first is None or last is None or last <= first:
        return None
    return last - first


def coverage(segments: Any, minutes: Any) -> float | None:
    """#3413: the share of the meeting's listed length (``minutes``) that its text segments span, or ``None`` when
    the length is missing or not positive, or the segments have no span."""
    try:
        seconds = float(minutes) * 60
    except (TypeError, ValueError):
        return None
    span = segment_span_seconds(segments)
    if span is None or not seconds > 0:
        return None
    return span / seconds


def thin_text(
    segments: Any,
    min_wpm: float | None = MIN_WORDS_PER_MINUTE,
    *,
    minutes: Any = None,
    min_coverage: float | None = MIN_COVERAGE,
) -> dict[str, Any] | None:
    """#3413: why this meeting's OpenPublica text is too thin to read, or ``None`` when it is full enough.

    Two checks, each off at ``None`` or 0:

    * **Words a minute** under ``min_wpm`` is ``openpublica_text_thin``. Text whose rate can't be measured is thin:
      there is nothing to read.
    * **Coverage** of the listed length (``minutes``) under ``min_coverage`` is ``openpublica_text_short``. Not
      checked when the meeting has no listed length."""
    if min_wpm:
        wpm = words_per_minute(segments)
        if wpm is None or wpm < min_wpm:
            return {
                "fallback_reason": THIN_TEXT_REASON,
                "words_per_minute": None if wpm is None else round(wpm, 1),
                "min_words_per_minute": min_wpm,
            }
    if min_coverage:
        share = coverage(segments, minutes)
        if share is not None and share < min_coverage:
            wpm = words_per_minute(segments)
            return {
                "fallback_reason": SHORT_TEXT_REASON,
                "words_per_minute": None if wpm is None else round(wpm, 1),
                "min_words_per_minute": min_wpm,
                "coverage": round(share, 3),
                "min_coverage": min_coverage,
            }
    return None


def has_speakers(segments: Any) -> bool:
    return isinstance(segments, list) and any(
        isinstance(s, dict) and s.get("speaker") is not None for s in segments
    )


# --- names ---------------------------------------------------------------------------------------------------

_SUFFIX = {"jr", "sr", "ii", "iii", "iv"}


def _tokens(name: str) -> list[str]:
    return [t for t in re.findall(r"[a-z']+", name.lower()) if t not in _SUFFIX]


def name_key(name: str) -> str:
    """'Dr. Jane Q. Smith Jr.' -> 'jane smith': first and last token, for matching rosters."""
    toks = [
        t
        for t in _tokens(name)
        if t not in {"dr", "mr", "mrs", "ms", "mayor", "councilor", "councilman"}
    ]
    return f"{toks[0]} {toks[-1]}" if len(toks) >= 2 else ""


#: #4892: a school board by name, when the jurisdiction type is missing (the jurisdictions join found no match).
_SCHOOL_BOARD_RE = re.compile(
    r"\b(?:schools?|board\s+of\s+(?:ed|education)|boe|isd|usd)\b",
    re.IGNORECASE,
)


def is_school_board(place: dict[str, Any] | None) -> bool:
    """A school board meeting: jurisdiction type ``school_district``, or a school word in the government's name, the
    body or the meeting title. A meeting we can't place at all counts as one, so no resident is named there."""
    if not place:
        return True
    if (place.get("jurisdiction_type") or "") == "school_district":
        return True
    text = " ".join(str(place.get(k) or "") for k in ("jurisdiction_name", "body_name", "title"))
    return bool(_SCHOOL_BOARD_RE.search(text))


_TITLE_WORDS = {"mr": "Mr.", "mrs": "Mrs.", "ms": "Ms.", "dr": "Dr.", "councilmember": "Councilmember"}


def derived_display(tokens: Any, title: str | None, source: str) -> str:
    """#4892: a heard name as stored in ``bronze_openpublica_speaker_name`` -> 'Jane Doe' or 'Councilmember Smith'."""
    words = [str(t).capitalize() for t in (tokens or []) if str(t).strip()]
    if source == "roll_call" and title:
        t = re.sub(r"\s+", "", title.lower())
        words.insert(0, _TITLE_WORDS.get(t, t.capitalize()))
    return " ".join(words)


def short_name(name: str) -> str:
    """'Portia Clark' -> 'Portia C.'; one word stays as it is. Private residents are shown only this way."""
    words = [
        w
        for w in re.split(r"\s+", name.strip())
        if w and w.lower().strip(".") not in _SUFFIX
    ]
    words = [
        w for w in words if w.lower().strip(".") not in {"dr", "mr", "mrs", "ms"}
    ] or words
    if len(words) < 2:
        return words[0].title() if words else ""
    return f"{words[0].title()} {words[-1][0].upper()}."


def speaker_name_map(speaker_names: Any) -> dict[int, str]:
    """``speaker_names`` JSON -> {speaker number: name}; entries without a usable name are left out."""
    out: dict[int, str] = {}
    if not isinstance(speaker_names, dict):
        return out
    for key, val in speaker_names.items():
        name = val.get("name") if isinstance(val, dict) else None
        if str(key).isdigit() and isinstance(name, str) and name.strip():
            out[int(key)] = _clean(name)
    return out


# --- role rules ----------------------------------------------------------------------------------------------

_RESIDENCE = re.compile(
    r"\b(i live (at|on|in|near)|i reside|i'm a resident|i am a resident|resident of|live at|"
    r"my address is|\d{1,5}\s+[a-z]+(?:\s+[a-z]+)?\s+(street|st|road|rd|avenue|ave|drive|dr|lane|ln|court|ct|"
    r"boulevard|blvd|circle|way|place)\b)",
    re.IGNORECASE,
)
_INTRO = re.compile(r"\b(my name is|name is|i'm|i am|this is)\b", re.IGNORECASE)
_CUE = re.compile(
    r"\b(the floor is yours|state your name|come (up|forward)|to the podium|have (two|three|2|3|five|5) minutes|"
    r"next speaker|next up)\b",
    re.IGNORECASE,
)
#: A resident speaks a few times; a speaker with more turns is a member, chair or staff, whatever cue came before.
MAX_PUBLIC_TURNS = 12
_PUBLIC_CONTEXT = re.compile(
    r"\b(public comment|public hearing|citizen|citizens' comments|open the floor|comments?)\b",
    re.IGNORECASE,
)


_MEMBER_TITLE = (
    r"(?:commissioner|councilman|councilwoman|councilor|councillor|council\s?member|alderman|alderwoman|"
    r"supervisor|trustee|selectman|mayor|chair(?:man|woman|person)?|vice[- ]chair|president)"
)
_TITLE_NAME = re.compile(rf"\b(?i:{_MEMBER_TITLE})\.?\s+([A-Z][a-z]+)")
_INTRO_TITLE = re.compile(
    rf"\b(?:i'm|i am|this is|my name is)\b[^.?!]{{0,40}}?\b{_MEMBER_TITLE}\b",
    re.IGNORECASE,
)
_ROLL_PROMPT = re.compile(
    r"\b(?:introduce (?:themselves|yourselves)|roll call|call the roll|call the meeting to order|members,? (?:please )?"
    r"(?:state|say) )",
    re.IGNORECASE,
)
#: A member's one-line answer in a roll or a round of introductions.
ROLL_ANSWER_WORDS = 14
_ROLL_ANSWER = re.compile(r"^\W*(?:here|present)\W*$", re.IGNORECASE)
_STAFF_WORD = r"(?:attorney|clerk|engineer|director|manager|administrator|chief)"
_STAFF_INTRO = re.compile(
    rf"\b(?:i'm|i am|this is|my name is)\b[^.?!]{{0,60}}?\b(?:city|town|county|deputy|assistant|our|the)?\s*{_STAFF_WORD}\b",
    re.IGNORECASE,
)
_STAFF_ADDRESS = re.compile(
    rf"\b(?:madam|mister|mr\.?|ms\.?|mrs\.?|city|town|county|deputy|our)\s+(?:\w+\s+)?{_STAFF_WORD}\b",
    re.IGNORECASE,
)
#: Roll calls and introductions of members happen at the start; a member's self-introduction by title counts then.
INTRO_WINDOW_SECONDS = 15 * 60
#: About 30 seconds of speech.
SHORT_SPEAKER_WORDS = 75


def is_self_introduction_resident(text: str) -> bool:
    """A self-introduction with a residence: "My name is ... I live at ..." or a street address."""
    return bool(_RESIDENCE.search(text)) and bool(
        _INTRO.search(text) or re.search(r"\d{1,5}\s+\w+", text)
    )


def apply_role_rules(
    turns: list[RawTurn],
    names: dict[int, str],
    official_keys: set[str],
    flagged_official_keys: set[str],
) -> tuple[dict[int, str], dict[int, str]]:
    """Roles by code: returns ({speaker: role}, {speaker: the rule that decided it}). Speakers no rule decides are
    absent. Official rules run first, then staff, then public; a decided speaker is never reset by a later rule.

    Officials: a roster name or surname (``gold.contact_official``) or ``is_official``; an answer of "here" to a roll
    call; a speaker addressed by title ("Commissioner Rumsey", "Madam Chair") at the end of the turn before theirs; a
    self-introduction by title in the first 15 minutes. Staff: a self-introduction or an address as attorney, clerk,
    engineer, director, manager, administrator or chief."""
    roles: dict[int, str] = {}
    basis: dict[int, str] = {}
    for sp, nm in names.items():
        key = name_key(nm)
        if key and key in flagged_official_keys:
            roles[sp], basis[sp] = "official", "comment_speaker.is_official"
        elif key and key in official_keys:
            roles[sp], basis[sp] = "official", "contact_official"
    surnames = {k.split()[-1] for k in official_keys | flagged_official_keys if k}
    for sp, nm in names.items():
        toks = _tokens(nm)
        if sp not in roles and toks and toks[-1] in surnames:
            roles[sp], basis[sp] = "official", "contact_official_surname"
    counts: dict[int, int] = {}
    for t in turns:
        counts[t.speaker] = counts.get(t.speaker, 0) + 1
    for i, t in enumerate(turns):
        if t.speaker in roles:
            continue
        before = turns[i - 1] if i else None
        if t.start <= INTRO_WINDOW_SECONDS and _ROLL_ANSWER.match(t.text):
            roles[t.speaker], basis[t.speaker] = "official", "roll_call"
        elif t.start <= INTRO_WINDOW_SECONDS and _INTRO_TITLE.search(t.text[:200]):
            roles[t.speaker], basis[t.speaker] = "official", "title_introduction"
        elif before and before.speaker != t.speaker:
            # only a title with a name counts, and only when the name is this speaker's or a roster surname; a bare
            # "Commissioner" or "Madam Chair" is said to and by members of the public too
            named = {m.lower() for m in _TITLE_NAME.findall(before.text[-90:])}
            own = set(_tokens(names.get(t.speaker, "")))
            if named & (own | surnames):
                roles[t.speaker], basis[t.speaker] = "official", "addressed_by_title"
    # members answer a roll or introduce themselves one after another when the chair asks, in the first 15 minutes
    for i, t in enumerate(turns):
        if t.start > INTRO_WINDOW_SECONDS or not _ROLL_PROMPT.search(t.text[-200:]):
            continue
        seen: set[int] = set()
        for nxt in turns[i + 1 : i + 12]:
            if nxt.speaker == t.speaker and len(nxt.text.split()) > ROLL_ANSWER_WORDS:
                break
            if len(nxt.text.split()) > ROLL_ANSWER_WORDS or nxt.speaker in seen:
                break
            seen.add(nxt.speaker)
            if nxt.speaker not in roles and nxt.speaker != t.speaker:
                roles[nxt.speaker], basis[nxt.speaker] = "official", "roll_block"
    # a speaker marked official only by an address, with at most 2 short turns (about 30 s), goes to Haiku instead
    words: dict[int, int] = {}
    for t in turns:
        words[t.speaker] = words.get(t.speaker, 0) + len(t.text.split())
    for sp in [k for k, v in basis.items() if v == "addressed_by_title"]:
        if counts[sp] <= 2 and words[sp] <= SHORT_SPEAKER_WORDS:
            del roles[sp], basis[sp]
    for i, t in enumerate(turns):
        if t.speaker in roles:
            continue
        before = turns[i - 1] if i else None
        if _STAFF_INTRO.search(t.text[:160]) and counts[t.speaker] > 1:
            roles[t.speaker], basis[t.speaker] = "staff", "staff_introduction"
        elif (
            before
            and before.speaker != t.speaker
            and len(before.text.split()) <= 40
            and not _STAFF_INTRO.search(before.text)
            and _STAFF_ADDRESS.search(before.text[-80:])
        ):
            roles[t.speaker], basis[t.speaker] = "staff", "addressed_as_staff"
    # a resident introduces themself with a residence in their first few turns
    first: dict[int, list[str]] = {}
    for t in turns:
        if len(first.setdefault(t.speaker, [])) < 3:
            first[t.speaker].append(t.text)
    for sp, texts in first.items():
        if (
            sp not in roles
            and counts[sp] <= MAX_PUBLIC_TURNS
            and any(is_self_introduction_resident(x) for x in texts)
        ):
            roles[sp], basis[sp] = "public", "self_introduction_residence"
    # the chair's cue marks the next different speaker as public, in a public-comment stretch
    for i, t in enumerate(turns):
        if (
            not _CUE.search(t.text)
            or roles.get(t.speaker) == "public"
            or counts[t.speaker] <= 2
        ):
            continue
        window = " ".join(x.text for x in turns[max(0, i - 6) : i + 1])
        if not _PUBLIC_CONTEXT.search(window):
            continue
        for nxt in turns[i + 1 : i + 3]:
            if nxt.speaker != t.speaker:
                if nxt.speaker not in roles and counts[nxt.speaker] <= MAX_PUBLIC_TURNS:
                    roles[nxt.speaker], basis[nxt.speaker] = "public", "chair_cue"
                break
    return roles, basis


# --- the Haiku call for what the rules left unknown ----------------------------------------------------------

ROLE_SYSTEM = (
    "You label the speakers of a US local-government meeting transcript by what they did in the meeting. For each "
    "speaker label, answer one role: official (an elected or appointed member of the body, or its presiding officer), "
    "staff (an employee presenting or answering for the government: clerk, manager, attorney, department head), "
    "public (a member of the public) or unknown. Answer unknown rather than public unless the lines show the person "
    "speaking as a member of the public: during public comment, giving a residence, or addressing the body as a "
    "resident. An invited presenter, a guest or anyone you can't place is unknown. Judge from the lines given and how "
    "often the label speaks: a label that speaks all through the meeting, moves, seconds, votes or discusses agenda "
    "items is a member or staff, and a member introducing themselves by occupation at the start is still a member. "
    "Never infer a person's health, religion, race, ethnicity, immigration status, age, family or any other personal "
    "trait. Reply with one JSON object, label to role, and nothing else."
)


def sample_turns(mine: list[RawTurn]) -> list[RawTurn]:
    """The first lines and a few spread over the rest: a member's opening introduction can look like a resident's."""
    if len(mine) <= ROLE_LINES_PER_LABEL:
        return mine
    head, rest = mine[:3], mine[3:]
    step = max(len(rest) // 3, 1)
    return head + rest[step - 1 :: step][:3]


def role_prompt(turns: list[RawTurn], labels: list[int], names: dict[int, str]) -> str:
    """Each unknown label's turn count and sampled lines (names given by the transcript included), by label id."""
    lines: list[str] = []
    for sp in labels:
        mine = [t for t in turns if t.speaker == sp]
        shown = names.get(sp)
        lines.append(
            f"op:S{sp}: {len(mine)} turns in the meeting"
            + (f", introduced as {shown}" if shown else "")
        )
        lines.extend(
            f"  - [{t.start}s] {t.text[:ROLE_CHARS_PER_LINE]}"
            for t in sample_turns(mine)
        )
    return "Speakers:\n" + "\n".join(lines) + "\n\nReturn the JSON object."


def parse_roles(text: str, labels: list[int]) -> dict[int, str]:
    """The model's JSON reply -> {speaker: role}, for asked labels only and valid roles only."""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return {}
    out: dict[int, str] = {}
    for key, val in data.items() if isinstance(data, dict) else []:
        num = re.sub(r"\D", "", str(key))
        role = str(val).strip().lower()
        if num.isdigit() and int(num) in labels and role in ROLES:
            out[int(num)] = role
    return out


def estimate_role_usd(model: str, prompt: str) -> float:
    """The most one role call can cost: the prompt at about 3 characters a token, the output at its cap."""
    from llm.claude import meeting_pass2 as p2

    return p2.estimate_usd(
        model, len(ROLE_SYSTEM + prompt) // 3 + 50, output_tokens=ROLE_MAX_OUTPUT_TOKENS
    )


def ask_roles(
    turns: list[RawTurn],
    labels: list[int],
    names: dict[int, str],
    *,
    model: str = HAIKU_MODEL,
    client: Any = None,
) -> tuple[dict[int, str], float]:
    """One Haiku call (``llm.claude.text_client.call_claude_text``): returns the roles and the call's cost."""
    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import call_claude_text

    prompt = role_prompt(turns, labels, names)
    result = call_claude_text(
        model=model,
        system=ROLE_SYSTEM,
        user_text=prompt,
        max_tokens=ROLE_MAX_OUTPUT_TOKENS,
        effort="low",
        client=client,
    )
    rate_in, rate_out = p2.rates(model, "interactive")
    cost = (
        (result.input_tokens or 0) * rate_in + (result.output_tokens or 0) * rate_out
    ) / 1e6
    return parse_roles(result.text, labels), round(cost, 5)


# --- one meeting ---------------------------------------------------------------------------------------------


def build_meeting(
    video_id: str,
    segments: list[dict[str, Any]],
    speaker_names: Any,
    official_keys: set[str],
    flagged_official_keys: set[str],
    *,
    budget_usd: float | None = None,
    use_model: bool = True,
    client: Any = None,
    derived_names: dict[int, tuple[str, str]] | None = None,
    school_board: bool = False,
) -> MeetingTurns:
    """Turns, roles and names for one meeting. The Haiku call is skipped (labels stay unknown) when every label has a
    role, when ``use_model`` is False, or when its worst case would pass ``budget_usd``.

    ``derived_names`` (#4892) is ``{speaker number: (name, name_source)}`` from ``bronze_openpublica_speaker_name``:
    names heard in the meeting for numbers OpenPublica left unnamed. They fill only those numbers. An official keeps a
    derived name from their own introduction or the roll call, never from a chair call. For anyone else a derived name
    is dropped at a school board meeting and after a roll call (a title and surname alone can't make "First L."), and
    otherwise shortened like every other name."""
    turns = merge_segments(segments)
    raw_names = speaker_name_map(speaker_names)
    derived_source: dict[int, str] = {}
    for sp, (nm, source) in (derived_names or {}).items():
        if sp not in raw_names and nm and nm.strip():
            raw_names[sp] = _clean(nm)
            derived_source[sp] = source
    roles, basis = apply_role_rules(
        turns, raw_names, official_keys, flagged_official_keys
    )
    present = sorted({t.speaker for t in turns})
    unknown = [sp for sp in present if sp not in roles]
    meeting = MeetingTurns(video_id, turns, roles, {}, basis)
    if unknown and use_model:
        prompt = role_prompt(turns, unknown, raw_names)
        worst = estimate_role_usd(HAIKU_MODEL, prompt)
        if budget_usd is not None and worst > budget_usd:
            logger.warning(
                "{}: role call worst case ${:.4f} passes the ${:.4f} left; labels stay unknown",
                video_id,
                worst,
                budget_usd,
            )
        else:
            got, cost = ask_roles(turns, unknown, raw_names, client=client)
            meeting.role_cost_usd, meeting.role_model_called = cost, True
            for sp, r in got.items():
                roles[sp], basis[sp] = r, "haiku"
    for sp in present:
        roles.setdefault(sp, "unknown")
        nm = raw_names.get(sp)
        if nm and sp in derived_source:
            if roles[sp] == "official":
                # a chair call can land on whoever answers it; an official's name comes from their own words or
                # the roll call only, so a resident's name never shows on an official
                if derived_source[sp] == "chair_call":
                    nm = None
            elif school_board or derived_source[sp] == "roll_call":
                nm = None
        if nm:  # officials keep the full name; everyone else is "First L."
            meeting.names[sp] = nm if roles[sp] == "official" else short_name(nm)
    return meeting


def write_turns(meeting: MeetingTurns, out_dir: Path, stamp: str) -> Path:
    d = out_dir / meeting.video_id
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"turns-{SOURCE_NAME}-{stamp}.txt"
    path.write_text("\n".join(meeting.lines()) + "\n", encoding="utf-8")
    if meeting.role_cost_usd:
        # a settled Claude call whose Pass 2 report isn't written yet: audio_extract.pending_on_disk counts paid_usd
        (d / f"roles-{SOURCE_NAME}-{stamp}-pending.json").write_text(
            json.dumps(
                {
                    "paid_usd": meeting.role_cost_usd,
                    "model": HAIKU_MODEL,
                    "requests": 0,
                    "role_call": True,
                }
            )
        )
    return path


def role_stats_path(out_dir: Path, video_id: str, stamp: str) -> Path:
    return out_dir / video_id / f"roles-{SOURCE_NAME}-{stamp}.json"


# --- database ------------------------------------------------------------------------------------------------


def fetch_meeting_inputs(
    meeting_ids: list[str], database_url: str | None = None
) -> dict[str, dict[str, Any]]:
    """Read-only: per OpenPublica meeting id, its segments, speaker_names, official name keys and flagged names."""
    import psycopg2
    from psycopg2.extras import RealDictCursor

    from llm.gemini.analyze_backlog import _resolve_database_url

    out: dict[str, dict[str, Any]] = {}
    conn = psycopg2.connect(_resolve_database_url(database_url))
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT meeting_id, raw -> 'segments' AS segments, speaker_names "
                "FROM bronze.bronze_openpublica_transcript WHERE meeting_id = ANY(%s)",
                [meeting_ids],
            )
            for r in cur.fetchall():
                out[r["meeting_id"]] = {
                    "segments": r["segments"],
                    "speaker_names": r["speaker_names"],
                    "official_keys": set(),
                    "flagged": set(),
                    "derived_names": {},
                    "school_board": False,
                }
            # #4892: names heard in the meeting for speaker numbers OpenPublica left unnamed
            cur.execute("SELECT to_regclass('bronze.bronze_openpublica_speaker_name') IS NOT NULL AS ok")
            if cur.fetchone()["ok"]:
                cur.execute(
                    "SELECT meeting_id, speaker_number, name_source, name_tokens, title_token "
                    "FROM bronze.bronze_openpublica_speaker_name "
                    "WHERE meeting_id = ANY(%s) AND name_source IN ('self_intro', 'chair_call', 'roll_call')",
                    [meeting_ids],
                )
                for r in cur.fetchall():
                    if r["meeting_id"] in out:
                        out[r["meeting_id"]]["derived_names"][int(r["speaker_number"])] = (
                            derived_display(r["name_tokens"], r["title_token"], r["name_source"]),
                            r["name_source"],
                        )
            cur.execute(
                "SELECT meeting_id, jurisdiction_name, state_code, jurisdiction_type, title, body_name "
                "FROM gold.meeting_openpublica WHERE meeting_id = ANY(%s)",
                [meeting_ids],
            )
            places = {r["meeting_id"]: r for r in cur.fetchall()}
            for mid, data in out.items():
                data["school_board"] = is_school_board(places.get(mid))
            cur.execute(
                "SELECT meeting_id, speaker_name FROM bronze.bronze_openpublica_comment_speaker "
                "WHERE is_official AND meeting_id = ANY(%s)",
                [meeting_ids],
            )
            for r in cur.fetchall():
                if r["meeting_id"] in out and name_key(r["speaker_name"] or ""):
                    out[r["meeting_id"]]["flagged"].add(name_key(r["speaker_name"]))
            by_place: dict[tuple[str, str], set[str]] = {}
            for mid, p in places.items():
                if mid not in out or not p["jurisdiction_name"]:
                    continue
                key = (p["jurisdiction_name"], p["state_code"])
                if key not in by_place:
                    cur.execute(
                        "SELECT full_name FROM gold.contact_official WHERE state_code = %s AND jurisdiction ILIKE %s",
                        [p["state_code"], p["jurisdiction_name"] + "%"],
                    )
                    by_place[key] = {
                        name_key(x["full_name"] or "") for x in cur.fetchall()
                    } - {""}
                out[mid]["official_keys"] = by_place[key]
    finally:
        conn.close()
    return out


# --- CLI -----------------------------------------------------------------------------------------------------


def openpublica_id(video_id: str) -> str:
    return (
        video_id.split(":", 1)[1] if video_id.startswith("openpublica:") else video_id
    )


def run(
    meetings: list[dict[str, Any]],
    out_dir: Path,
    *,
    database_url: str | None = None,
    budget_usd: float | None = None,
    use_model: bool = True,
    min_wpm: float | None = MIN_WORDS_PER_MINUTE,
    min_coverage: float | None = MIN_COVERAGE,
) -> list[dict[str, Any]]:
    """Write a turn file for each meeting with speaker segments; the rows say which was written and what it cost.

    A meeting whose text is thin (``thin_text``, #3413) gets no turn file and no role call: its row is
    ``status: text_thin`` with the words per minute, so the batch can hand it to Gemini."""
    ids = [openpublica_id(m["video_id"]) for m in meetings]
    inputs = fetch_meeting_inputs(ids, database_url)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    rows: list[dict[str, Any]] = []
    left = budget_usd
    for m in meetings:
        vid = m["video_id"]
        data = inputs.get(openpublica_id(vid))
        if not data or not has_speakers(data["segments"]):
            logger.info("{}: no speaker segments", vid)
            rows.append(
                {"video_id": vid, "status": "no_speaker_segments", "cost_usd": 0.0}
            )
            continue
        # a stand-in length (minutes_known false: OpenPublica gave no duration) is not checked
        minutes = m.get("minutes") if m.get("minutes_known", True) else None
        thin = thin_text(data["segments"], min_wpm, minutes=minutes, min_coverage=min_coverage)
        if thin and thin["fallback_reason"] == SHORT_TEXT_REASON:
            logger.warning(
                "{}: OpenPublica text covers {:.0%} of the {} listed minutes (floor {:.0%}); not read from it",
                vid, thin["coverage"], m.get("minutes"), thin["min_coverage"],
            )
        elif thin:
            logger.warning(
                "{}: OpenPublica text is thin ({} words a minute, floor {}); not read from it",
                vid, thin["words_per_minute"], thin["min_words_per_minute"],
            )
        if thin:
            rows.append({"video_id": vid, "status": "text_thin", "cost_usd": 0.0, **thin})
            continue
        meeting = build_meeting(
            vid,
            data["segments"],
            data["speaker_names"],
            data["official_keys"],
            data["flagged"],
            budget_usd=left,
            use_model=use_model,
            derived_names=data.get("derived_names"),
            school_board=data.get("school_board", False),
        )
        path = write_turns(meeting, out_dir, stamp)
        if left is not None:
            left -= meeting.role_cost_usd
        row = {
            "video_id": vid,
            "status": "written",
            "turns_file": str(path),
            "turns": len(meeting.turns),
            "speakers": len(meeting.roles),
            "role_mix_turns": meeting.role_mix(),
            "role_basis": {f"op:S{k}": v for k, v in meeting.role_basis.items()},
            "role_model_called": meeting.role_model_called,
            "cost_usd": meeting.role_cost_usd,
        }
        role_stats_path(out_dir, vid, stamp).write_text(json.dumps(row, indent=1))
        rows.append(row)
        logger.success(
            "{}: {} turns, roles {}, ${:.5f}",
            vid,
            row["turns"],
            row["role_mix_turns"],
            row["cost_usd"],
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.openpublica.turns", description=__doc__.splitlines()[0]
    )
    ap.add_argument(
        "--meetings",
        required=True,
        help='JSON list of {"video_id": "openpublica:<id>", ...}',
    )
    ap.add_argument(
        "--out-dir", required=True, help="the batch cache, data/cache/gemini_audio"
    )
    ap.add_argument(
        "--cap-usd",
        type=float,
        default=None,
        help="most the Haiku role calls may cost together",
    )
    ap.add_argument(
        "--no-model",
        action="store_true",
        help="rules only: no Haiku call, labels left unknown stay unknown",
    )
    ap.add_argument(
        "--min-openpublica-wpm",
        type=float,
        default=MIN_WORDS_PER_MINUTE,
        help="#3413: skip a meeting whose text runs below this many words a minute (0 = no check)",
    )
    ap.add_argument(
        "--min-openpublica-coverage",
        type=float,
        default=MIN_COVERAGE,
        help="#3413: skip a meeting whose text spans less than this share of its listed minutes (0 = no check)",
    )
    ap.add_argument("--database-url", default=None)
    ns = ap.parse_args(argv)
    meetings = json.loads(Path(ns.meetings).read_text())
    rows = run(
        [m if isinstance(m, dict) else {"video_id": m} for m in meetings],
        Path(ns.out_dir),
        database_url=ns.database_url,
        budget_usd=ns.cap_usd,
        use_model=not ns.no_model,
        min_wpm=ns.min_openpublica_wpm,
        min_coverage=ns.min_openpublica_coverage,
    )
    print(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
