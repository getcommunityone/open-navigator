"""Student events and school-district passages (#2021).

Two rules for the meeting passages we serve, both about students (AGENTS.md, "Minors and students": never name, quote
or tag a child or student identified in a meeting):

1. ``STUDENT_EVENT_TITLE_RE`` marks a recording whose title says it is a student event (a banquet, graduation, awards
   night, honors night, signing day, prom ...) and not a governing-body meeting. The dbt mart ``student_event_video``
   applies the same pattern (a test compares the two), and the API applies it to ``event_title`` so those recordings
   never serve a passage or count as a meeting. A title that also names a board, council, commission, committee, meeting
   or session is a meeting with a recognition item, handled by rule 2.
2. ``redact_school_given_names`` rewrites a passage from a school-district recording: a standalone given first name that
   is not an ordinary word, a title-led adult or a place becomes "a student"; and when a religion word is in the same
   sentence as a name that was removed, the passage is withheld (``None``) because a religion is never tied to a
   private person.

Both are pure functions. The patterns are PostgreSQL ARE (``\\y`` is a word boundary); ``python_re`` converts one to
Python's ``re``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Optional

from core_lib.privacy.news_gate import ORDINARY_WORDS, given_names

# Title words of a student (or school) event. PostgreSQL ARE, case-insensitive (``~*``).
STUDENT_EVENT_WORDS_RE = (
    r"\y(banquets?|graduations?|commencements?|awards|recognitions?\s+(?:ceremony|night|banquet|assembly)"
    r"|senior\s+night|honor\s+roll|honors?\s+night|scholarships?\s+(?:night|awards?|banquet)|signing\s+day"
    r"|student\s+(?:showcase|celebration)|prom|pep\s+rally)\y"
)
# Words of a governing-body meeting: a title with one of these is not a bare student event.
MEETING_WORDS_RE = r"\y(council|commission|committee|board|boe|meeting|session)\y"


def python_re(pattern: str) -> re.Pattern[str]:
    """A PostgreSQL ARE pattern above as a case-insensitive Python regex (``\\y`` becomes ``\\b``)."""
    return re.compile(pattern.replace(r"\y", r"\b"), re.IGNORECASE)


_STUDENT_RE = python_re(STUDENT_EVENT_WORDS_RE)
_MEETING_RE = python_re(MEETING_WORDS_RE)


def student_event_reason(title: Optional[str]) -> Optional[str]:
    """The matched event word ("banquet", "graduation" ...) when the title marks a student event, else None."""
    if not title or _MEETING_RE.search(title):
        return None
    m = _STUDENT_RE.search(title)
    return m.group(1).lower() if m else None


def is_student_event_title(title: Optional[str]) -> bool:
    return student_event_reason(title) is not None


def student_event_sql_predicate(title_expr: str) -> str:
    """A PostgreSQL boolean expression: true when ``title_expr`` is NOT a student event (null title: true)."""
    return (
        f"NOT (coalesce({title_expr}, '') ~* '{STUDENT_EVENT_WORDS_RE}' "
        f"AND coalesce({title_expr}, '') !~* '{MEETING_WORDS_RE}')"
    )


# ---------------------------------------------------------------------------------------------- given names

STUDENT_MASK = "a student"
RELIGION_WORDS = ("church", "churches", "mosque", "synagogue", "temple", "faith")
_RELIGION_RE = re.compile(r"\b(?:" + "|".join(RELIGION_WORDS) + r")\b", re.IGNORECASE)
_ABBREV = ("mr", "mrs", "ms", "dr", "st", "mt", "jr", "sr", "ft", "jan")
_SENTENCE_RE = re.compile(
    r".+?(?:(?<!\b" + r")(?<!\b".join(_ABBREV) + r")[.!?]+(?:\s+|$)|$)", re.DOTALL | re.IGNORECASE
)
_NAME_RE = re.compile(r"(?<![\w'’-])([A-Z][a-z]+)(?:(?=['’]s\b)|(?![\w'’-])|(?=['’](?![a-z])))")
# A given name after one of these is an adult or a place ("Dr. Maria Lopez", "Mayor Grant", "Coach Mike").
_TITLE_BEFORE_RE = re.compile(
    r"(?:\b(?:mr|mrs|ms|miss|mx|dr|doctor|mayor|chair|chairman|chairwoman|chairperson|superintendent|principal|"
    r"coach|director|commissioner|councilman|councilwoman|councilmember|member|trustee|president|vice|senator|"
    r"representative|judge|sheriff|chief|reverend|pastor|father|sister|brother|saint|st|fort|ft|mount|mt|lake|"
    r"port|new|san|santa|los|las|el|la)\.?\s+)$",
    re.IGNORECASE,
)


# Months that are also given names. One counts as the month only where the words beside it say so (#5551).
_MONTH_GIVEN_NAMES = frozenset({"jan", "april", "june", "august"})
_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december"
    r"|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?"
)
_DAY_WORD = (
    r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth"
    r"|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth|(?:twenty|thirty)[\s-](?:first|second|third|fourth"
    r"|fifth|sixth|seventh|eighth|ninth))\b"
)
_JOIN = r"\s*(?:,\s*(?:and\s+|or\s+)?|/|&|[-–—]|\b(?:and|or|to|through|thru)\b)\s*"
_MONTH_AFTER_RE = re.compile(
    rf"^\.?(?:\s+(?:the\s+)?\d|(?:\s*,|\s+of)\s*(?:19|20)\d\d\b|\s+(?:the\s+)?{_DAY_WORD}|{_JOIN}{_MONTH}"
    r"|(?:\s+(?:regular|special|monthly|board|school|town|spring|work|study|business))*\s+(?:meetings?|minutes|sessions?|hearings?|agendas?|elections?"
    r"|vacation|break|recess|financials?|payroll|warrants?|budget|workshop|retreat|graduation)\b)",
    re.IGNORECASE,
)
_MONTH_BEFORE_RE = re.compile(
    r"(?:\b(?:in|since|until|till|through|thru|during|early|late|mid|this|last|next|every|(?:month|end|beginning|middle|start)\s+of)"
    rf"[\s-]+|\b{_DAY_WORD}\s+of\s+|\b{_MONTH}{_JOIN})$",
    re.IGNORECASE,
)

# "14 April" and "the 14th of April", but not the second one in "On June 9 June spoke".
_DAY_BEFORE_RE = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?$", re.IGNORECASE)
_DATE_BEFORE_RE = re.compile(rf"\b{_MONTH}\s*\d{{1,2}}(?:st|nd|rd|th)?\s+$", re.IGNORECASE)


def _is_month(word: str, before: str, after: str) -> bool:
    """Whether "April", "June" or "August" is the month here ("June 9", "April vacation", "in June"), not a child."""
    if word not in _MONTH_GIVEN_NAMES:
        return False
    if _MONTH_AFTER_RE.search(after) or _MONTH_BEFORE_RE.search(before):
        return True
    return bool(_DAY_BEFORE_RE.search(before)) and not _DATE_BEFORE_RE.search(before)


def _kept_first_names(names: Iterable[str]) -> frozenset[str]:
    return frozenset(n.lower() for n in names)


def redact_school_given_names(
    text: Optional[str], *, keep: Iterable[str] = (), place_words: Iterable[str] = ()
) -> Optional[str]:
    """A school-district passage with each standalone given name replaced by "a student".

    Only Title Case words that are given names (``core_lib.privacy.given_names``) and not ordinary words
    (``ORDINARY_WORDS``) count. ``keep`` is lower-case first names to leave alone (the place's officials) and
    ``place_words`` are words of the jurisdiction's own name. A name after a title ("Dr. Maria") or the start of a
    longer place name is left, and so is a month ("June 9"). Returns ``None`` when a removed name shares a sentence with a religion word. A text with
    no name comes back unchanged (the same string).
    """
    if not text:
        return text
    names = given_names()
    skip = _kept_first_names(keep) | _kept_first_names(place_words) | ORDINARY_WORDS
    removed_in: set[int] = set()
    out: list[str] = []
    for si, sentence in enumerate(_SENTENCE_RE.findall(text)):
        last = 0
        pieces: list[str] = []
        for m in _NAME_RE.finditer(sentence):
            w = m.group(1)
            lw = w.lower()
            if lw not in names or lw in skip or _TITLE_BEFORE_RE.search(sentence[: m.start()]):
                continue
            if _is_month(lw, sentence[: m.start()], sentence[m.end(1) :]):
                continue
            pieces.append(sentence[last : m.start(1)])
            pieces.append("A student" if not sentence[: m.start()].strip() else STUDENT_MASK)
            last = m.end(1)
            removed_in.add(si)
        pieces.append(sentence[last:])
        new = "".join(pieces)
        if si in removed_in and _RELIGION_RE.search(sentence):
            return None
        out.append(new)
    return "".join(out)
