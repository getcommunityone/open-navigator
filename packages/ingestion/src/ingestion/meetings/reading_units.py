"""Reading units for a state's data center meetings (#3006).

A *unit* is one stretch of a meeting that a classifier may read: who is speaking, which side they take, whether they
ask a question. Every unit has exactly one kind, and no two units of a meeting overlap:

``comment``          a comment the splitter found (``ingestion.meetings.comment_segments``): for YouTube, its rows in
                     ``bronze.bronze_meeting_comment_segment``; for an Open Publica transcript with timed segments and
                     no speaker numbers, the same splitter run on those segments.
``turn``             a YouTube ``>>`` turn outside every comment unit.
``op_speaker_turn``  one speaker's run of segments in an Open Publica transcript that carries speaker numbers.
``window``           a data center passage with no speaker turn around it. It says the meeting discussed the subject
                     and nothing else: it is never a comment, a speaker, a side or a question, and is never sent to a
                     classifier.
``summary_bullet``   a comment line from Open Publica's own AI summary. Reported on its own line, never added to
                     transcript counts.

Rules a unit carries:

* ``public_evidence`` says why the unit may be a member of the public: ``introduction`` (the speaker introduces
  themself), ``chair_call`` (the chair calls the next speaker) or ``comment_section`` (inside an opened comment
  period). ``none`` means the role stays unknown, whatever a classifier says.
* ``possible_minor`` (the speaker says a child's age, grade or school) and school board or student meetings are never
  sent: the same rules as ``int_meeting_comment__turns`` and ``llm.typesafe.speaker_stance``.
* One source per meeting. A meeting held in both YouTube and Open Publica is read from YouTube, and an Open Publica
  meeting stored twice is read once. Two records are the same meeting when place and date match and their words
  overlap (``text_overlap``); the same date with different words is two meetings.

Writes ``bronze.bronze_meeting_reading_meeting`` (one row per meeting and what was decided about it) and
``bronze.bronze_meeting_reading_unit`` (one row per unit). Nothing is deleted: a unit a later build no longer makes is
kept with ``is_current = false``, so a reading keyed by its text can still be matched.

    python -m ingestion.meetings.reading_units --state AL --dry-run
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property
from typing import Any

from loguru import logger

from ingestion.meetings.comment_segments import (
    Anchor,
    Comment,
    Cue,
    Token,
    _section_flags,
    find_anchors,
    load_cues,
    segment_comments,
    tokenize,
)
from ingestion.youtube.speaker_intros import _MINOR_RE

# 2 (#3025): a window is checked for a possible minor's words, like every other kind.
BUILDER_VERSION = "reading_units/2"
TOPIC_SLUG = "data-centers"
UNIT_KINDS = ("comment", "turn", "op_speaker_turn", "window", "summary_bullet")
#: Kinds that have a speaker turn, so a classifier may read them. A window is presence only.
READABLE_KINDS = ("comment", "turn", "op_speaker_turn", "summary_bullet")

#: The same test as the dbt macro ``data_center_regex`` (a test keeps the two in step).
DATA_CENTER_REGEX = r"\b(data[ -]?cent(er|re)s?|datacent(er|re)s?|hyperscal(e|er|ers)?)\b"
DATA_CENTER_RE = re.compile(DATA_CENTER_REGEX, re.IGNORECASE)

#: ``llm.typesafe.speaker_stance.SCHOOL_BOARD_SQL`` in Python.
SCHOOL_BOARD_NAME_RE = re.compile(r"(school|\bisd\b|\busd\b|board\s+of\s+ed)", re.IGNORECASE)
SCHOOL_BOARD_TITLE_RE = re.compile(
    r"(schools?\s+board|school\s+district|school\s+committee|board\s+of\s+ed|\bboe\b|\busd\b|\bisd\b"
    r"|board\s+of\s+trustees.*school|student)",
    re.IGNORECASE,
)

MAX_UNIT_CHARS = 8000
CONTEXT_CHARS = 400
MIN_TURN_WORDS = 12
MIN_TURN_BREAKS = 5  # fewer ">>" than this and the captions don't really mark turns
PASSAGE_SLACK_SECONDS = 5.0
SAME_MEETING_OVERLAP = 0.2
SAME_MEETING_DAYS = 3
# With no date on one side, the wording alone has to say it is the same meeting, so the bar is higher.
SAME_MEETING_OVERLAP_UNDATED = 0.5


#: Videos that are about a meeting but are not one. The earlier Jev screen's meeting kind is used too.
NOT_A_MEETING_TITLE_RE = re.compile(r"\b(recap|highlights?|news\s+conference|press\s+conference)\b|mayor's\s+minutes", re.IGNORECASE)
NOT_A_MEETING_KINDS = ("not_government", "government_other")

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}
# "Washington" is left out: it is a person, a street and a city far more often than the state.
_STATE_RES = {
    name: re.compile(r"(?<!west )(?<!ar)\b" + re.escape(name) + r"\b", re.IGNORECASE) for name in STATE_NAMES.values()
}
OTHER_STATE_MIN_MENTIONS = 3


def state_mentions(text: str) -> dict[str, int]:
    """How often each state is named in the text."""
    out = {name: len(rx.findall(text or "")) for name, rx in _STATE_RES.items()}
    return {name: n for name, n in out.items() if n}


def other_state(home: str, video: Mapping[str, int], channel: Mapping[str, int]) -> str | None:
    """The other state a video belongs to, by its own words, or None.

    A channel of a place with the same name in another state gets filed under ours (a Tennessee county's planning
    commission under the Alabama county of that name). A video is held back when it names another state at least
    OTHER_STATE_MIN_MENTIONS times and three times as often as the home state, or when its whole channel never names
    the home state and names another that often. It is a hold, not a move: nothing is assigned to the other state.
    """

    def top(counts: Mapping[str, int]) -> tuple[str, int]:
        rest = [(n, name) for name, n in counts.items() if name != home]
        if not rest:
            return "", 0
        n, name = max(rest)
        return name, n

    name, n = top(video)
    if n >= OTHER_STATE_MIN_MENTIONS and n >= 3 * max(video.get(home, 0), 1):
        return name
    name, n = top(channel)
    if channel.get(home, 0) == 0 and n >= OTHER_STATE_MIN_MENTIONS:
        return name
    return None


#: A school board meeting whose name and title don't say so ("Board Meeting | 11-10-2026" on a county's channel) is
#: known by its wording: the superintendent comes up again and again, and school words far outnumber council words.
SCHOOL_BOARD_MIN_SUPERINTENDENT = 10
SCHOOL_BOARD_WORD_RATIO = 3
_SUPERINTENDENT_RE = re.compile(r"\bsuperintendent\b", re.IGNORECASE)
_SCHOOL_WORD_RE = re.compile(r"\b(superintendent|board of education|school board|students?|principals?|teachers?)\b", re.IGNORECASE)
_COUNCIL_WORD_RE = re.compile(r"\b(council|commission|commissioners?|mayor)\b", re.IGNORECASE)


def school_board_wording(text: str | None) -> bool:
    """True when a transcript reads as a school board meeting, whatever its title says."""
    if not text:
        return False
    if len(_SUPERINTENDENT_RE.findall(text)) < SCHOOL_BOARD_MIN_SUPERINTENDENT:
        return False
    school = len(_SCHOOL_WORD_RE.findall(text))
    council = len(_COUNCIL_WORD_RE.findall(text))
    return school > SCHOOL_BOARD_WORD_RATIO * council


def is_school_board(jurisdiction_name: str | None, meeting_title: str | None, text: str | None = None) -> bool:
    return bool(
        SCHOOL_BOARD_NAME_RE.search(jurisdiction_name or "")
        or SCHOOL_BOARD_TITLE_RE.search(meeting_title or "")
        or school_board_wording(text)
    )


def says_data_center(text: str | None) -> bool:
    return bool(DATA_CENTER_RE.search(text or ""))


@dataclass(frozen=True)
class TopicSpec:
    """What the builder needs to know about one topic: its words, and where its meetings and passages are read from."""

    slug: str
    #: Python form (``\b`` word edges). dbt holds the same pattern with ``\y`` (``int_topic_reading__topic``).
    regex: str
    meetings_sql: str
    passages_sql: str
    no_item_sql: str
    no_item_status: str = "no_topic_item"

    @cached_property
    def pattern(self) -> re.Pattern[str]:
        return re.compile(self.regex, re.IGNORECASE)

    @property
    def postgres_regex(self) -> str:
        return self.regex.replace(chr(92) + "b", chr(92) + "y")

    def says(self, text: str | None) -> bool:
        return bool(self.pattern.search(text or ""))


def _shingles(text: str, n: int = 4, cap: int = 60000) -> set[str]:
    words = re.findall(r"[a-z0-9']+", (text or "").lower())[:cap]
    return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}


def text_overlap(a: str, b: str) -> float:
    """Share of the shorter text's 4-word runs that the other text also has. The same recording captioned twice
    shares many; two different meetings share almost none."""
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


@dataclass(frozen=True)
class Passage:
    passage_index: int
    start_seconds: float | None
    text: str


@dataclass
class Unit:
    video_id: str
    unit_kind: str
    start_seconds: float | None
    end_seconds: float | None
    unit_text: str
    start_key: str
    context_before: str = ""
    match_basis: str = ""
    public_evidence: str = "none"
    evidence_text: str | None = None
    intro_name: str | None = None
    possible_minor: bool = False
    source_ref: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    topic_slug: str = TOPIC_SLUG

    @property
    def sent_text(self) -> str:
        """Exactly what a classifier is sent for this unit."""
        return f"CONTEXT BEFORE:\n{self.context_before}\n\nSEGMENT:\n{self.unit_text[:MAX_UNIT_CHARS]}"

    @property
    def text_sha256(self) -> str:
        return hashlib.sha256(self.sent_text.encode("utf-8")).hexdigest()

    @property
    def reading_unit_id(self) -> str:
        # Data center ids keep their first form (stored readings carry them). Every other topic's id starts with the
        # topic, so the same words of a meeting can be a unit of two topics.
        key = f"{self.video_id}|{self.unit_kind}|{self.start_key}|{self.text_sha256}"
        if self.topic_slug != TOPIC_SLUG:
            key = f"{self.topic_slug}|{key}"
        return hashlib.md5(key.encode()).hexdigest()


def _start_key(seconds: float | None, fallback: str) -> str:
    return f"s:{seconds:.3f}" if seconds is not None else fallback


def _possible_minor(text: str, context_before: str) -> bool:
    """A child's age, grade or school anywhere in what would be sent (the context and the whole unit), not only near
    its start: a student may say so late. This also holds back an adult who mentions a school, which is the safe
    side of the rule."""
    return bool(_MINOR_RE.search(context_before + " " + text))


def _token_index_at_time(tokens: Sequence[Token], seconds: float) -> int:
    lo, hi = 0, len(tokens)
    while lo < hi:
        mid = (lo + hi) // 2
        if tokens[mid].t < seconds - 1e-6:
            lo = mid + 1
        else:
            hi = mid
    return min(lo, max(len(tokens) - 1, 0))


def _context_before(tokens: Sequence[Token], text: str, first_index: int) -> str:
    if not tokens:
        return ""
    end = tokens[first_index].char_start
    return text[max(0, end - CONTEXT_CHARS) : end].strip()


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float, slack: float = 0.0) -> bool:
    return a_start < b_end - slack and b_start < a_end - slack


def _passage_in(passages: Sequence[Passage], start: float, end: float) -> bool:
    return any(
        p.start_seconds is not None and start - PASSAGE_SLACK_SECONDS <= p.start_seconds <= end + PASSAGE_SLACK_SECONDS
        for p in passages
    )


def comment_evidence(boundary_basis: str, in_section: bool) -> str:
    """Why a splitter comment may be a member of the public, from how the splitter found its start."""
    start = (boundary_basis or "").split(">", 1)[0]
    if "self_intro" in start:
        return "introduction"
    if start == "chair_call":
        return "chair_call"
    return "comment_section" if in_section else "none"


def anchor_evidence(
    tokens: Sequence[Token],
    text: str,
    anchors: Sequence[Anchor],
    section: Sequence[bool],
    first_index: int,
    last_index: int,
) -> tuple[str, str | None, str | None]:
    """(public_evidence, evidence_text, intro_name) for a unit that spans tokens first_index..last_index.

    An introduction in the unit's first 60 words, or a chair call in the 60 words before it (or its first 10), or an
    opened comment section at its start. ``none`` otherwise.
    """
    if not tokens:
        return "none", None, None

    def quote(idx: int) -> str:
        cs = tokens[idx].char_start
        return text[cs : cs + 140].strip()

    intro_limit = min(first_index + 60, last_index)
    for a in anchors:
        if "self_intro" in a.kind and first_index <= a.token_index <= intro_limit:
            return "introduction", quote(a.token_index), a.name
    for a in anchors:
        if a.kind.startswith("chair_call") and first_index - 60 <= a.token_index <= min(first_index + 10, last_index):
            return "chair_call", quote(max(a.token_index - 12, 0)), None
    if section and section[first_index]:
        return "comment_section", None, None
    return "none", None, None


@dataclass(frozen=True)
class Turn:
    first_index: int
    last_index: int
    start_seconds: float
    end_seconds: float
    text: str


def turns_from_tokens(tokens: Sequence[Token]) -> list[Turn]:
    """``>>`` turns: each starts at a word that follows a turn mark and runs to the next mark."""
    starts = [i for i, t in enumerate(tokens) if t.turn_break]
    if len(starts) < MIN_TURN_BREAKS:
        return []
    out: list[Turn] = []
    for n, first in enumerate(starts):
        last = (starts[n + 1] - 1) if n + 1 < len(starts) else len(tokens) - 1
        end = tokens[starts[n + 1]].t if n + 1 < len(starts) else tokens[last].t
        out.append(Turn(first, last, tokens[first].t, end, " ".join(t.text for t in tokens[first : last + 1])))
    return out


def _window_units(video_id: str, passages: Sequence[Passage], units: Sequence[Unit]) -> list[Unit]:
    """Passages no unit covers: presence only. Timed windows are kept apart from each other and from every unit."""
    out: list[Unit] = []
    spans = [(u.start_seconds, u.end_seconds) for u in units if u.start_seconds is not None and u.end_seconds is not None]
    taken: list[float] = []
    for p in sorted(passages, key=lambda x: (x.start_seconds is None, x.start_seconds or 0.0, x.passage_index)):
        if p.start_seconds is not None:
            if any(s - PASSAGE_SLACK_SECONDS <= p.start_seconds <= e + PASSAGE_SLACK_SECONDS for s, e in spans):
                continue
            if any(abs(p.start_seconds - t) < 1.0 for t in taken):
                continue
            taken.append(p.start_seconds)
        out.append(
            Unit(
                video_id=video_id,
                unit_kind="window",
                start_seconds=p.start_seconds,
                end_seconds=None,
                unit_text=p.text or "",
                start_key=_start_key(p.start_seconds, f"p:{p.passage_index}"),
                match_basis="passage",
                source_ref=f"passage:{p.passage_index}",
                # A window is sent whole, with no speaker to go by: a child's age, grade or school anywhere in it holds
                # it back, as for every other kind (#3025 review; before, a window was never checked).
                possible_minor=_possible_minor(p.text or "", ""),
            )
        )
    return out


def _comment_units(
    video_id: str,
    comments: Sequence[Mapping[str, Any]],
    passages: Sequence[Passage],
    tokens: Sequence[Token],
    text: str,
    topic: TopicSpec | None = None,
) -> list[Unit]:
    """Splitter comments that are about the topic (data centers when none is given): in their own words, at a data center passage, or in a block of
    comments (one comment period) where at least half of three or more are."""
    direct: dict[int, str] = {}
    for i, c in enumerate(comments):
        if (topic or DATA_CENTERS).says(c["comment_text"]):
            direct[i] = "own_words"
        elif _passage_in(passages, float(c["start_seconds"]), float(c["end_seconds"])):
            direct[i] = "passage_overlap"
    by_block: dict[Any, list[int]] = {}
    for i, c in enumerate(comments):
        by_block.setdefault(c.get("block_index"), []).append(i)
    basis = dict(direct)
    for members in by_block.values():
        hits = sum(1 for i in members if i in direct)
        if len(members) >= 3 and hits * 2 >= len(members):
            for i in members:
                basis.setdefault(i, "same_block")
    out: list[Unit] = []
    for i, c in enumerate(comments):
        if i not in basis:
            continue
        start, end = float(c["start_seconds"]), float(c["end_seconds"])
        context = _context_before(tokens, text, _token_index_at_time(tokens, start)) if tokens else ""
        body = c["comment_text"] or ""
        out.append(
            Unit(
                video_id=video_id,
                unit_kind="comment",
                start_seconds=start,
                end_seconds=end,
                unit_text=body,
                start_key=_start_key(start, ""),
                context_before=context,
                match_basis=basis[i],
                public_evidence=comment_evidence(c.get("boundary_basis") or "", bool(c.get("in_public_comment_section"))),
                evidence_text=c.get("intro_text"),
                intro_name=c.get("intro_name"),
                possible_minor=_possible_minor((c.get("intro_text") or "") + " " + body, context),
                source_ref=f"comment_segment:{c['comment_segment_id']}",
                extra={"boundary_basis": c.get("boundary_basis"), "block_index": c.get("block_index")},
            )
        )
    return out


def youtube_units(
    video_id: str,
    cues: Sequence[Cue],
    comments: Sequence[Mapping[str, Any]],
    passages: Sequence[Passage],
    topic: TopicSpec | None = None,
) -> list[Unit]:
    """Units of one YouTube meeting: splitter comments first, then ``>>`` turns outside them, then windows."""
    tokens, text = tokenize(cues) if cues else ([], "")
    units = _comment_units(video_id, comments, passages, tokens, text, topic)
    spans = [(u.start_seconds, u.end_seconds) for u in units]
    if tokens:
        anchors = find_anchors(tokens, text)
        section = _section_flags(tokens, text)
        for turn in turns_from_tokens(tokens):
            if len(turn.text.split()) < MIN_TURN_WORDS:
                continue
            if any(_overlaps(turn.start_seconds, turn.end_seconds, s, e) for s, e in spans):
                continue
            if (topic or DATA_CENTERS).says(turn.text):
                basis = "own_words"
            elif _passage_in(passages, turn.start_seconds, turn.end_seconds):
                basis = "passage_overlap"
            else:
                continue
            evidence, quote, name = anchor_evidence(tokens, text, anchors, section, turn.first_index, turn.last_index)
            context = _context_before(tokens, text, turn.first_index)
            units.append(
                Unit(
                    video_id=video_id,
                    unit_kind="turn",
                    start_seconds=turn.start_seconds,
                    end_seconds=turn.end_seconds,
                    unit_text=_centre_on_term(turn.text, topic),
                    start_key=_start_key(turn.start_seconds, ""),
                    context_before=context,
                    match_basis=basis,
                    public_evidence=evidence,
                    evidence_text=quote,
                    intro_name=name,
                    possible_minor=_possible_minor(turn.text, context),
                    extra={"full_chars": len(turn.text)},
                )
            )
    units, dropped = separate(units)
    windows = _window_units(video_id, passages, units)
    for w in windows:
        w.extra["overlap_dropped_in_meeting"] = dropped
    units.extend(windows)
    return sorted(units, key=lambda u: (u.start_seconds is None, u.start_seconds or 0.0, u.start_key))


def _centre_on_term(text: str, topic: TopicSpec | None = None) -> str:
    """A long turn is cut to MAX_UNIT_CHARS around its first topic word (its start, when it has none)."""
    if len(text) <= MAX_UNIT_CHARS:
        return text
    m = (topic or DATA_CENTERS).pattern.search(text)
    lo = max(0, (m.start() if m else 0) - MAX_UNIT_CHARS // 4)
    lo = min(lo, len(text) - MAX_UNIT_CHARS)
    return text[lo : lo + MAX_UNIT_CHARS]


def op_cues(raw_segments: Any) -> tuple[list[Cue], list[int | None]]:
    """Open Publica's timed segments as cues, and each cue's speaker number (None when it has none)."""
    if isinstance(raw_segments, str):
        try:
            raw_segments = json.loads(raw_segments)
        except ValueError:
            return [], []
    rows: list[tuple[float, float, str, int | None]] = []
    for seg in raw_segments if isinstance(raw_segments, list) else []:
        if not isinstance(seg, dict):
            continue
        try:
            start, end = float(seg.get("start")), float(seg.get("end") or seg.get("start"))
        except (TypeError, ValueError):
            continue
        body = str(seg.get("text") or "").strip()
        if not body:
            continue
        speaker = seg.get("speaker")
        rows.append((start, max(end - start, 0.0), body, int(speaker) if isinstance(speaker, int) else None))
    rows.sort(key=lambda r: r[0])
    return [Cue(r[0], r[1], r[2]) for r in rows], [r[3] for r in rows]


def openpublica_units(
    video_id: str,
    raw_segments: Any,
    speaker_names: Any,
    passages: Sequence[Passage],
    bullets: Sequence[Mapping[str, Any]],
    topic: TopicSpec | None = None,
) -> list[Unit]:
    """Units of one Open Publica meeting: its speaker turns when the transcript numbers its speakers, else the
    splitter's comments on its timed segments; then windows; then its summary bullets."""
    cues, speakers = op_cues(raw_segments)
    names = speaker_names if isinstance(speaker_names, dict) else {}
    units: list[Unit] = []
    if cues:
        tokens, text = tokenize(cues)
        anchors = find_anchors(tokens, text) if tokens else []
        section = _section_flags(tokens, text) if tokens else []
        if len({s for s in speakers if s is not None}) >= 2:
            runs: list[list[int]] = []
            for i, spk in enumerate(speakers):
                if runs and speakers[runs[-1][-1]] == spk:
                    runs[-1].append(i)
                else:
                    runs.append([i])
            for run in runs:
                spk = speakers[run[0]]
                body = " ".join(cues[i].text.strip() for i in run)
                start, end = cues[run[0]].start, cues[run[-1]].end
                if spk is None or len(body.split()) < MIN_TURN_WORDS:
                    continue
                if (topic or DATA_CENTERS).says(body):
                    basis = "own_words"
                elif _passage_in(passages, start, end):
                    basis = "passage_overlap"
                else:
                    continue
                first = _token_index_at_time(tokens, start)
                last = max(_token_index_at_time(tokens, end) - 1, first)
                evidence, quote, name = anchor_evidence(tokens, text, anchors, section, first, last)
                info = names.get(str(spk)) if isinstance(names.get(str(spk)), dict) else None
                attribution = (info or {}).get("attribution") or {}
                if evidence != "introduction" and attribution.get("basis") == "self_introduction":
                    evidence, quote, name = "introduction", attribution.get("evidence_quote"), (info or {}).get("name")
                context = _context_before(tokens, text, first)
                units.append(
                    Unit(
                        video_id=video_id,
                        unit_kind="op_speaker_turn",
                        start_seconds=start,
                        end_seconds=end,
                        unit_text=_centre_on_term(body, topic),
                        start_key=_start_key(start, ""),
                        context_before=context,
                        match_basis=basis,
                        public_evidence=evidence,
                        evidence_text=quote,
                        intro_name=name,
                        possible_minor=_possible_minor(body, context),
                        extra={"speaker_number": spk, "full_chars": len(body)},
                    )
                )
        else:
            found: list[Comment] = segment_comments(video_id, cues)
            rows = [
                {
                    "comment_segment_id": c.comment_segment_id,
                    "block_index": c.block_index,
                    "start_seconds": c.start_seconds,
                    "end_seconds": c.end_seconds,
                    "comment_text": c.comment_text,
                    "intro_text": c.intro_text,
                    "intro_name": c.intro_name,
                    "boundary_basis": c.boundary_basis,
                    "in_public_comment_section": c.in_public_comment_section,
                }
                for c in found
            ]
            units.extend(_comment_units(video_id, rows, passages, tokens, text, topic))
    units, _dropped = separate(units)
    units.extend(_window_units(video_id, passages, units))
    units.sort(key=lambda u: (u.start_seconds is None, u.start_seconds or 0.0, u.start_key))
    for b in bullets:
        body = b.get("comment_text") or ""
        units.append(
            Unit(
                video_id=video_id,
                unit_kind="summary_bullet",
                start_seconds=None,
                end_seconds=None,
                unit_text=body,
                start_key=f"b:{b['openpublica_meeting_comment_id']}",
                match_basis="summary",
                public_evidence="none",
                possible_minor=_possible_minor(body, ""),
                source_ref=f"openpublica_meeting_comment:{b['openpublica_meeting_comment_id']}",
                extra={"is_official": b.get("is_official"), "speaker_role": b.get("speaker_role")},
            )
        )
    return units


#: Caption cues overlap, so two comments in a row can share a few seconds at their boundary.
BOUNDARY_OVERLAP_SECONDS = 6.0


def separate(units: Sequence[Unit]) -> tuple[list[Unit], int]:
    """Units of one meeting with no overlap in time, and how many were left out to get there.

    Two units in a row that share up to BOUNDARY_OVERLAP_SECONDS at their boundary are both kept, and the earlier
    one's end is moved to the later one's start (its words are not changed). A unit that overlaps the one before it
    by more than that is left out: the same speech is never counted twice.
    """
    timed = sorted(
        (u for u in units if u.start_seconds is not None and u.end_seconds is not None),
        key=lambda u: (u.start_seconds, u.end_seconds),
    )
    kept: list[Unit] = []
    dropped = 0
    for u in timed:
        if kept:
            prev = kept[-1]
            shared = prev.end_seconds - u.start_seconds
            if shared > BOUNDARY_OVERLAP_SECONDS:
                dropped += 1
                continue
            if shared > 0:
                prev.extra["end_seconds_before_trim"] = prev.end_seconds
                prev.end_seconds = u.start_seconds
        kept.append(u)
    untimed = [u for u in units if u.start_seconds is None or u.end_seconds is None]
    return kept + untimed, dropped


def assert_no_overlap(units: Sequence[Unit]) -> None:
    """Timed units of one meeting never overlap, and no key repeats."""
    timed = sorted(
        (u for u in units if u.start_seconds is not None and u.end_seconds is not None),
        key=lambda u: (u.start_seconds, u.end_seconds),
    )
    for a, b in itertools.pairwise(timed):
        if a.end_seconds > b.start_seconds + 1e-6:
            raise ValueError(f"{a.video_id}: {a.unit_kind} {a.start_key} overlaps {b.unit_kind} {b.start_key}")
    for w in units:
        if w.unit_kind != "window" or w.start_seconds is None:
            continue
        for u in timed:
            if u.start_seconds <= w.start_seconds <= u.end_seconds:
                raise ValueError(f"{w.video_id}: window {w.start_key} starts inside {u.unit_kind} {u.start_key}")
    keys = [(u.unit_kind, u.start_key, u.text_sha256) for u in units]
    if len(keys) != len(set(keys)):
        raise ValueError(f"{units[0].video_id}: a unit key repeats")


# ----------------------------------------------------------------------------------------------------------------
# Warehouse
# ----------------------------------------------------------------------------------------------------------------

MEETING_TABLE = "bronze.bronze_meeting_reading_meeting"
UNIT_TABLE = "bronze.bronze_meeting_reading_unit"

DDL = f"""
CREATE TABLE IF NOT EXISTS {MEETING_TABLE} (
    video_id           text NOT NULL,
    topic_slug         text NOT NULL,
    source             text NOT NULL,
    meeting_id         text,
    state_code         text NOT NULL,
    jurisdiction_id    text,
    jurisdiction_name  text,
    meeting_date       date,
    meeting_title      text,
    status             text NOT NULL,
    same_meeting_as    text,
    same_meeting_overlap numeric,
    has_timing         boolean NOT NULL,
    transcript_chars   integer,
    status_note        text,
    builder_version    text NOT NULL,
    built_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, topic_slug)
);
ALTER TABLE {MEETING_TABLE} ADD COLUMN IF NOT EXISTS status_note text;
CREATE TABLE IF NOT EXISTS {UNIT_TABLE} (
    reading_unit_id    text PRIMARY KEY,
    video_id           text NOT NULL,
    topic_slug         text NOT NULL,
    source             text NOT NULL,
    state_code         text NOT NULL,
    unit_kind          text NOT NULL,
    unit_index         integer NOT NULL,
    start_seconds      numeric,
    end_seconds        numeric,
    start_key          text NOT NULL,
    unit_text          text NOT NULL,
    context_before     text NOT NULL DEFAULT '',
    sent_text_sha256   text NOT NULL,
    sent_text_chars    integer NOT NULL,
    match_basis        text NOT NULL,
    public_evidence    text NOT NULL,
    evidence_text      text,
    intro_name         text,
    possible_minor     boolean NOT NULL DEFAULT false,
    is_readable        boolean NOT NULL,
    source_ref         text,
    extra              jsonb NOT NULL DEFAULT '{{}}'::jsonb,
    is_current         boolean NOT NULL DEFAULT true,
    builder_version    text NOT NULL,
    built_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS bronze_meeting_reading_unit_video_idx ON {UNIT_TABLE} (video_id);
"""

MEETINGS_SQL = """
    SELECT mm.video_id, mm.source, nullif(mm.meeting_id, '') AS meeting_id, max(mm.jurisdiction_id),
           max(mm.jurisdiction_name), max(mm.meeting_date), max(mm.meeting_title)
    FROM gold.data_center_meeting_mention mm
    WHERE mm.state_code = %(state)s
    GROUP BY 1, 2, 3
    ORDER BY 1
"""
PASSAGES_SQL = """
    SELECT video_id, passage_index, start_seconds, evidence
    FROM gold.data_center_meeting_mention WHERE state_code = %(state)s ORDER BY video_id, passage_index
"""
NO_ITEM_SQL = "SELECT video_id FROM gold.data_center_meeting_lean WHERE state_code = %(state)s AND excluded_no_item"
STUDENT_SQL = "SELECT video_id FROM gold.student_event_video"
KIND_SQL = """
    SELECT DISTINCT ON (video_id) video_id, meeting_kind
    FROM bronze.bronze_transcript_screen_jev WHERE video_id = ANY(%(ids)s) ORDER BY video_id, screened_at DESC
"""
CHANNEL_SQL = "SELECT video_id, max(channel_id) FROM bronze.bronze_event_youtube WHERE video_id = ANY(%(ids)s) GROUP BY 1"
COMMENTS_SQL = """
    SELECT comment_segment_id, video_id, comment_index, block_index, start_seconds, end_seconds, comment_text,
           intro_text, intro_name, boundary_basis, in_public_comment_section
    FROM bronze.bronze_meeting_comment_segment WHERE video_id = ANY(%(ids)s) ORDER BY video_id, comment_index
"""
YT_TEXT_SQL = "SELECT video_id, raw_text FROM bronze.bronze_event_youtube_transcript WHERE video_id = ANY(%(ids)s)"
OP_SQL = """
    SELECT meeting_id, raw -> 'segments', raw -> 'speaker_names', transcript_text
    FROM bronze.bronze_openpublica_transcript WHERE meeting_id = ANY(%(ids)s)
"""
BULLETS_SQL = """
    SELECT c.openpublica_meeting_comment_id, c.meeting_id, c.comment_text, c.is_official, c.speaker_role
    FROM gold.openpublica_meeting_comment c
    LEFT JOIN gold.openpublica_meeting_vote v ON v.openpublica_meeting_vote_id = c.openpublica_meeting_vote_id
    WHERE c.meeting_id = ANY(%(ids)s)
      AND (c.comment_text ~* %(regex)s
           OR coalesce(v.item_label, '') || ' ' || coalesce(v.outcome_text, '') ~* %(regex)s)
    ORDER BY c.meeting_id, c.comment_index
"""

#: Every topic but data centers: its passages come from one dbt model, and its words from another.
TOPIC_PASSAGE_TABLE = "intermediate.int_topic_reading__passage"
TOPIC_TABLE = "intermediate.int_topic_reading__topic"
TOPIC_MEETINGS_SQL = f"""
    SELECT p.video_id, p.source, nullif(p.meeting_id, '') AS meeting_id, max(p.jurisdiction_id),
           max(p.jurisdiction_name), max(p.meeting_date), max(p.meeting_title)
    FROM {TOPIC_PASSAGE_TABLE} p
    WHERE p.state_code = %(state)s AND p.topic_slug = %(topic)s
    GROUP BY 1, 2, 3
    ORDER BY 1
"""
TOPIC_PASSAGES_SQL = f"""
    SELECT video_id, passage_index, start_seconds, evidence
    FROM {TOPIC_PASSAGE_TABLE} WHERE state_code = %(state)s AND topic_slug = %(topic)s ORDER BY video_id, passage_index
"""
#: The earlier meeting-level screen, where a topic has one: the meeting has no item on the topic.
TOPIC_NO_ITEM_SQL = """
    SELECT CASE WHEN source = 'openpublica' AND video_id NOT LIKE 'openpublica:%%' THEN 'openpublica:' || video_id
                ELSE video_id END
    FROM gold.topic_meeting_lean WHERE state_code = %(state)s AND topic_slug = %(topic)s AND excluded_no_item
"""
TOPIC_REGEX_SQL = f"SELECT keyword_regex FROM {TOPIC_TABLE} WHERE topic_slug = %(topic)s"

DATA_CENTERS = TopicSpec(
    slug=TOPIC_SLUG,
    regex=DATA_CENTER_REGEX,
    meetings_sql=MEETINGS_SQL,
    passages_sql=PASSAGES_SQL,
    no_item_sql=NO_ITEM_SQL,
    no_item_status="no_data_center_item",
)


def topic_spec(conn: Any, slug: str) -> TopicSpec:
    """The spec of a topic. Data centers keep their own marts; any other topic must be in ``int_topic_reading__topic``."""
    if slug == TOPIC_SLUG:
        return DATA_CENTERS
    with conn.cursor() as cur:
        cur.execute(TOPIC_REGEX_SQL, {"topic": slug})
        row = cur.fetchone()
    conn.commit()
    if not row or not row[0]:
        raise SystemExit(f"{slug!r} is not a topic the unit readings cover (seed unit_reading_scope; {TOPIC_TABLE})")
    return TopicSpec(
        slug=slug,
        regex=row[0].replace(chr(92) + "y", chr(92) + "b"),
        meetings_sql=TOPIC_MEETINGS_SQL,
        passages_sql=TOPIC_PASSAGES_SQL,
        no_item_sql=TOPIC_NO_ITEM_SQL,
    )


@dataclass
class Meeting:
    video_id: str
    source: str
    meeting_id: str | None
    jurisdiction_id: str | None
    jurisdiction_name: str | None
    meeting_date: date | None
    meeting_title: str | None
    status: str = "read"
    same_meeting_as: str | None = None
    same_meeting_overlap: float | None = None
    has_timing: bool = False
    transcript_chars: int | None = None
    text: str = ""
    status_note: str | None = None


def _place_groups(meetings: Sequence[Meeting]) -> list[list[Meeting]]:
    """Meetings of one place, grouped when they share a jurisdiction id or a jurisdiction name (the same government
    reaches us from two channels, one matched to an id and one only named)."""
    group_of: dict[str, int] = {}
    groups: list[list[Meeting]] = []
    for m in meetings:
        keys = [k for k in (m.jurisdiction_id and f"id:{m.jurisdiction_id}",
                            m.jurisdiction_name and f"name:{m.jurisdiction_name.strip().lower()}") if k]
        if not keys:
            keys = ["place:none"]  # no place at all: still compared with each other, so one meeting is not two
        found = sorted({group_of[k] for k in keys if k in group_of})
        if found:
            index = found[0]
            for other in found[1:]:
                groups[index].extend(groups[other])
                groups[other] = []
                for key, value in group_of.items():
                    if value == other:
                        group_of[key] = index
        else:
            index = len(groups)
            groups.append([])
        groups[index].append(m)
        for k in keys:
            group_of[k] = index
    return [g for g in groups if g]


def mark_same_meetings(meetings: Sequence[Meeting]) -> None:
    """Sets status ``duplicate`` on a meeting already held from a better source, so each meeting is counted once.
    YouTube beats Open Publica; between two records of one source, the one matched to a government id and then the
    longer transcript is kept. Only meetings still ``read`` are compared.

    The same meeting reaches us twice in two ways: from YouTube and from Open Publica, and from two YouTube channels
    of one city. Sources date it a day or two apart (an upload date against the meeting's own date), so a record is
    compared with every kept meeting of the same place within SAME_MEETING_DAYS, and it is the wording that decides:
    the same date with different words is two meetings. A record with no date is compared with every kept meeting of
    its place, at the higher SAME_MEETING_OVERLAP_UNDATED.
    """
    for members in _place_groups([m for m in meetings if m.status == "read"]):
        if len(members) < 2:
            continue
        ranked = sorted(
            members,
            key=lambda m: (m.source != "youtube", m.jurisdiction_id is None, -(m.transcript_chars or 0), m.video_id),
        )
        kept: list[Meeting] = []
        for m in ranked:
            match: tuple[Meeting, float] | None = None
            for k in kept:
                dated = m.meeting_date is not None and k.meeting_date is not None
                if dated and abs((m.meeting_date - k.meeting_date).days) > SAME_MEETING_DAYS:
                    continue
                overlap = text_overlap(m.text, k.text)
                needed = SAME_MEETING_OVERLAP if dated else SAME_MEETING_OVERLAP_UNDATED
                if overlap >= needed and (match is None or overlap > match[1]):
                    match = (k, overlap)
            if match:
                m.status, m.same_meeting_as, m.same_meeting_overlap = "duplicate", match[0].video_id, round(match[1], 3)
            else:
                kept.append(m)


def build(conn: Any, state: str, topic: TopicSpec | None = None) -> tuple[list[Meeting], dict[str, list[Unit]]]:
    topic = topic or DATA_CENTERS
    scope = {"state": state, "topic": topic.slug}
    with conn.cursor() as cur:
        cur.execute(topic.meetings_sql, scope)
        meetings = [Meeting(*row) for row in cur.fetchall()]
        cur.execute(topic.passages_sql, scope)
        passages: dict[str, list[Passage]] = {}
        for vid, idx, start, evidence in cur.fetchall():
            passages.setdefault(vid, []).append(Passage(int(idx), float(start) if start is not None else None, evidence or ""))
        cur.execute(topic.no_item_sql, scope)
        no_item = {r[0] for r in cur.fetchall()}
        cur.execute(STUDENT_SQL)
        student = {r[0] for r in cur.fetchall()}
        yt_ids = [m.video_id for m in meetings if m.source == "youtube"]
        op_ids = [m.meeting_id for m in meetings if m.source == "openpublica" and m.meeting_id]
        cues_by_video = load_cues(cur, yt_ids) if yt_ids else {}
        cur.execute(YT_TEXT_SQL, {"ids": yt_ids})
        yt_text: dict[str, str] = {}
        for vid, raw_text in cur.fetchall():
            if len(raw_text or "") > len(yt_text.get(vid, "")):
                yt_text[vid] = raw_text or ""
        cur.execute(KIND_SQL, {"ids": yt_ids})
        kind_of = dict(cur.fetchall())
        cur.execute(CHANNEL_SQL, {"ids": yt_ids})
        channel_of = dict(cur.fetchall())
        cur.execute(COMMENTS_SQL, {"ids": yt_ids})
        cols = [d[0] for d in cur.description]
        comments: dict[str, list[dict[str, Any]]] = {}
        for row in cur.fetchall():
            rec = dict(zip(cols, row))
            comments.setdefault(rec["video_id"], []).append(rec)
        cur.execute(OP_SQL, {"ids": op_ids})
        op_raw = {r[0]: (r[1], r[2], r[3] or "") for r in cur.fetchall()}
        cur.execute(BULLETS_SQL, {"ids": op_ids, "regex": topic.postgres_regex})
        cols = [d[0] for d in cur.description]
        bullets: dict[str, list[dict[str, Any]]] = {}
        for row in cur.fetchall():
            rec = dict(zip(cols, row))
            bullets.setdefault(rec["meeting_id"], []).append(rec)
    conn.commit()

    for m in meetings:
        if m.source == "youtube":
            m.text = yt_text.get(m.video_id, "")
            m.has_timing = m.video_id in cues_by_video
        else:
            segments, _names, text = op_raw.get(m.meeting_id or "", (None, None, ""))
            m.text = text
            m.has_timing = bool(op_cues(segments)[0])
        m.transcript_chars = len(m.text) or None

    home = STATE_NAMES.get(state, "")
    mentions = {m.video_id: state_mentions(f"{m.meeting_title or ''} {m.text}") for m in meetings}
    by_channel: dict[str, dict[str, int]] = {}
    for m in meetings:
        channel = channel_of.get(m.video_id)
        if channel:
            total = by_channel.setdefault(channel, {})
            for name, n in mentions[m.video_id].items():
                total[name] = total.get(name, 0) + n
    for m in meetings:
        elsewhere = None
        if m.source == "youtube" and home:
            elsewhere = other_state(home, mentions[m.video_id], by_channel.get(channel_of.get(m.video_id) or "", {}))
        if is_school_board(m.jurisdiction_name, m.meeting_title, m.text):
            m.status = "school_board"
            if not is_school_board(m.jurisdiction_name, m.meeting_title):
                m.status_note = "reads as a school board meeting (superintendent and school words)"
        elif m.video_id in student:
            m.status = "student_event"
        elif elsewhere:
            counts = mentions[m.video_id]
            m.status = "other_state"
            m.status_note = f"names {elsewhere} {counts.get(elsewhere, 0)} times and {home} {counts.get(home, 0)} times"
        elif m.source == "youtube" and (
            kind_of.get(m.video_id) in NOT_A_MEETING_KINDS or NOT_A_MEETING_TITLE_RE.search(m.meeting_title or "")
        ):
            m.status = "not_a_meeting"
            m.status_note = f"screen kind {kind_of.get(m.video_id)}; title {m.meeting_title!r}"
        elif m.video_id in no_item:
            m.status = topic.no_item_status
    mark_same_meetings(meetings)

    units: dict[str, list[Unit]] = {}
    for m in meetings:
        if m.status != "read":
            continue
        ps = passages.get(m.video_id, [])
        if m.source == "youtube":
            found = youtube_units(m.video_id, cues_by_video.get(m.video_id, []), comments.get(m.video_id, []), ps, topic)
        else:
            segments, names, _text = op_raw.get(m.meeting_id or "", (None, None, ""))
            found = openpublica_units(m.video_id, segments, names, ps, bullets.get(m.meeting_id or "", []), topic)
        for u in found:
            u.topic_slug = topic.slug
        if found:
            assert_no_overlap(found)
        units[m.video_id] = found
    return meetings, units


def write(
    conn: Any,
    state: str,
    meetings: Sequence[Meeting],
    units: Mapping[str, Sequence[Unit]],
    topic: TopicSpec | None = None,
) -> None:
    from psycopg2.extras import Json, execute_values

    slug = (topic or DATA_CENTERS).slug
    source_of = {m.video_id: m.source for m in meetings}
    with conn.cursor() as cur:
        cur.execute(DDL)
        execute_values(
            cur,
            f"INSERT INTO {MEETING_TABLE} (video_id, topic_slug, source, meeting_id, state_code, jurisdiction_id, "
            "jurisdiction_name, meeting_date, meeting_title, status, same_meeting_as, same_meeting_overlap, has_timing, "
            "transcript_chars, status_note, builder_version) VALUES %s ON CONFLICT (video_id, topic_slug) DO UPDATE SET "
            "source = excluded.source, meeting_id = excluded.meeting_id, state_code = excluded.state_code, "
            "jurisdiction_id = excluded.jurisdiction_id, jurisdiction_name = excluded.jurisdiction_name, "
            "meeting_date = excluded.meeting_date, meeting_title = excluded.meeting_title, status = excluded.status, "
            "same_meeting_as = excluded.same_meeting_as, same_meeting_overlap = excluded.same_meeting_overlap, "
            "has_timing = excluded.has_timing, transcript_chars = excluded.transcript_chars, "
            "status_note = excluded.status_note, "
            "builder_version = excluded.builder_version, built_at = now()",
            [
                (m.video_id, slug, m.source, m.meeting_id, state, m.jurisdiction_id, m.jurisdiction_name,
                 m.meeting_date, m.meeting_title, m.status, m.same_meeting_as, m.same_meeting_overlap, m.has_timing,
                 m.transcript_chars, m.status_note, BUILDER_VERSION)
                for m in meetings
            ],
        )
        # Nothing is deleted: units this build no longer makes are kept, marked not current.
        cur.execute(f"UPDATE {UNIT_TABLE} SET is_current = false WHERE state_code = %s AND topic_slug = %s", (state, slug))
        rows = []
        for vid, found in units.items():
            for i, u in enumerate(found):
                rows.append(
                    (u.reading_unit_id, vid, slug, source_of[vid], state, u.unit_kind, i, u.start_seconds,
                     u.end_seconds, u.start_key, u.unit_text, u.context_before, u.text_sha256, len(u.sent_text),
                     u.match_basis, u.public_evidence, u.evidence_text, u.intro_name, u.possible_minor,
                     u.unit_kind in READABLE_KINDS and not u.possible_minor, u.source_ref, Json(u.extra), True,
                     BUILDER_VERSION)
                )
        if rows:
            execute_values(
                cur,
                f"INSERT INTO {UNIT_TABLE} (reading_unit_id, video_id, topic_slug, source, state_code, unit_kind, "
                "unit_index, start_seconds, end_seconds, start_key, unit_text, context_before, sent_text_sha256, "
                "sent_text_chars, match_basis, public_evidence, evidence_text, intro_name, possible_minor, is_readable, "
                "source_ref, extra, is_current, builder_version) VALUES %s ON CONFLICT (reading_unit_id) DO UPDATE SET "
                "unit_index = excluded.unit_index, end_seconds = excluded.end_seconds, match_basis = excluded.match_basis, "
                "public_evidence = excluded.public_evidence, evidence_text = excluded.evidence_text, "
                "intro_name = excluded.intro_name, possible_minor = excluded.possible_minor, "
                "is_readable = excluded.is_readable, source_ref = excluded.source_ref, extra = excluded.extra, "
                "is_current = true, builder_version = excluded.builder_version, built_at = now()",
                rows,
                page_size=500,
            )
    conn.commit()


def summarize(meetings: Sequence[Meeting], units: Mapping[str, Sequence[Unit]]) -> dict[str, Any]:
    from collections import Counter

    by_status = Counter(f"{m.source}:{m.status}" for m in meetings)
    kinds: Counter[str] = Counter()
    evidence: Counter[str] = Counter()
    minors = 0
    for found in units.values():
        for u in found:
            kinds[u.unit_kind] += 1
            if u.unit_kind in ("comment", "turn", "op_speaker_turn"):
                evidence[f"{u.unit_kind}:{u.public_evidence}"] += 1
            minors += u.possible_minor
    return {
        "meetings": dict(sorted(by_status.items())),
        "units_by_kind": dict(sorted(kinds.items())),
        "evidence": dict(sorted(evidence.items())),
        "possible_minor_units": minors,
        "meetings_with_units": sum(1 for v in units.values() if v),
    }


def _dsn(explicit: str | None) -> str:
    url = explicit or os.environ.get("OPEN_NAVIGATOR_DATABASE_URL")
    if not url:
        raise SystemExit("Set OPEN_NAVIGATOR_DATABASE_URL or pass --dsn")
    return url


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--state", required=True, help="two-letter state code, e.g. AL")
    parser.add_argument("--topic", default=TOPIC_SLUG, help="topic slug (curated_topics.query_id); default data-centers")
    parser.add_argument("--dsn", help="Postgres URL (default: OPEN_NAVIGATOR_DATABASE_URL)")
    parser.add_argument("--dry-run", action="store_true", help="build and report; write nothing")
    args = parser.parse_args(argv)

    import psycopg2

    with psycopg2.connect(_dsn(args.dsn)) as conn:
        topic = topic_spec(conn, args.topic)
        meetings, units = build(conn, args.state.upper(), topic)
        summary = summarize(meetings, units)
        logger.info("{}", json.dumps(summary, indent=1))
        if args.dry_run:
            logger.success("dry run: nothing written")
        else:
            write(conn, args.state.upper(), meetings, units, topic)
            logger.success("{} meetings and {} units -> {}", len(meetings), sum(map(len, units.values())), UNIT_TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
