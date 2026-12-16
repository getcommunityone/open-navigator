"""Who was at a meeting, from its minutes' attendance list and its transcript's roll call (#2482).

Rosters go stale; meetings show who is serving now. This module reads the two places a meeting names its members,
with regular expressions only (no model, no network, no database):

* **Minutes attendance lists** (``source = 'minutes'``): "Present: Mayor Ann Cole, Council Members Bo Diaz and
  Cy Ford". A title carries over to the names after it until the next title, so "Council Members A, B and C" gives
  three council members. Only the ``Present`` list is read; ``Absent``, ``Staff present`` and ``Also present`` are not.
* **Transcript roll calls** (``source = 'transcript'``): the clerk calls a title and name and the next words are
  "here" or "present": "Councilmember Casey? >> Here."

Privacy (AGENTS.md "Privacy and data ethics"): a name is kept only when it is said with an official title. A name in
an attendance list with no title, a self-introduced speaker or a resident is never returned, so nothing here can
make a private person an official.

Rows follow the contract for ``bronze.bronze_meeting_attendance`` (one row per meeting x named member, PK
``(meeting_id, member_name_key)``); the caller adds ``meeting_id``. (The issue first named it
``bronze_meeting_roll_call``; that name went to the roll-call votes of #3299 in ``ingestion.meetings.roll_call``.) Design:
``web_docs/docs/development/officials-seen-in-meetings.md``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EXTRACTOR_VERSION = "attendance_v1"

#: Official titles, longest first so "Vice Mayor" wins over "Mayor". Each maps to the title we store.
_TITLES: tuple[tuple[str, str], ...] = (
    (r"mayor\s+pro[\s-]+tem(?:pore)?", "Mayor Pro Tem"),
    (r"vice[\s-]+mayor", "Vice Mayor"),
    (r"deputy\s+mayor", "Deputy Mayor"),
    (r"mayor", "Mayor"),
    (r"vice[\s-]+chair(?:man|woman|person)?", "Vice Chair"),
    (r"chair(?:man|woman|person)?", "Chair"),
    (r"vice[\s-]+president", "Vice President"),
    (r"president", "President"),
    (r"council\s*(?:members?|m[ae]n|wom[ae]n|persons?|ors?)", "Council Member"),
    (r"alder(?:man|men|woman|women|persons?)", "Alder"),
    (r"commissioners?", "Commissioner"),
    (r"supervisors?", "Supervisor"),
    (r"select(?:men|man|woman|women|\s*board\s+members?)", "Select Board Member"),
    (r"trustees?", "Trustee"),
    (r"board\s+members?", "Board Member"),
    (r"directors?", "Director"),
    (r"legislators?", "Legislator"),
    (r"freeholders?", "Freeholder"),
)
_TITLE_RE = "|".join(f"(?:{p})" for p, _ in _TITLES)
_TITLE_START = re.compile(rf"^\s*(?P<title>{_TITLE_RE})\b\.?\s*", re.IGNORECASE)

#: A person's name as written in a list: two to four capitalised words (initials, hyphens and apostrophes allowed),
#: or a single capitalised surname in a roll call.
_WORD = r"(?:[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*|[A-Z]\.|Mc[A-Z][a-z]+|O'[A-Z][a-z]+)"
_FULL_NAME = re.compile(rf"^(?P<name>{_WORD}(?:\s+{_WORD}){{1,3}})$")
#: Staff job words. An item holding one is a staff member ("Planner Joe Smith"), never a carried-over member.
_STAFF_WORDS = re.compile(
    r"\b(?:planner|engineer|attorney|counsel|manager|clerk|administrator|treasurer|secretary|chief|officer|"
    r"assistant|coordinator|superintendent|staff|recorder|auditor|deputy|inspector|librarian)\b",
    re.IGNORECASE,
)
_SUFFIX = re.compile(r",?\s+(?:Jr|Sr|II|III|IV)\.?$")
_SURNAME = re.compile(rf"^(?P<name>{_WORD}(?:\s+{_WORD}){{0,2}})$")

_PRESENT = re.compile(
    r"(?im)^[ \t]*(?:(?:members?|council(?:\s+members)?|commissioners?|board(?:\s+members)?)\s+)?present"
    r"(?:\s+were)?\s*[:\-–—]\s*(?P<list>.+?)(?=^[ \t]*(?:absent|excused|staff|also|others?|guests?|"
    r"call\s+to\s+order|approval|minutes)\b|\n[ \t]*\n|\Z)",
    re.DOTALL,
)
_SPLIT = re.compile(r"\s*(?:;|,|\band\b|&|\n)\s*")
_ROLL = re.compile(
    rf"\b(?P<title>{_TITLE_RE})\.?\s+(?P<name>{_WORD}(?:\s+{_WORD}){{0,2}})\s*[?.,]?\s*(?:>>\s*)?"
    r"(?P<answer>here|present)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RollCallMember:
    """One named member at one meeting (a ``bronze_meeting_attendance`` row, without ``meeting_id``)."""

    member_name: str
    member_name_key: str
    title: str
    source: str  # 'minutes' | 'transcript'
    matched_text: str
    char_offset: int
    extractor_version: str = EXTRACTOR_VERSION


def name_key(name: str) -> str:
    """Lowercase letters and single spaces: the key members are matched on across meetings."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z\s]", "", (name or "").lower())).strip()


def _canonical_title(raw: str) -> str:
    for pattern, title in _TITLES:
        if re.fullmatch(pattern, raw.strip(), re.IGNORECASE):
            return title
    return raw.strip().title()


def from_minutes(text: str) -> list[RollCallMember]:
    """Members in the minutes' ``Present`` list, each with an official title (carried over a run of names)."""
    out: dict[str, RollCallMember] = {}
    for block in _PRESENT.finditer(text or ""):
        title: str | None = None
        list_start = block.start("list")
        body = block.group("list")
        cursor = 0
        for sep in [*_SPLIT.finditer(body), None]:
            end = sep.start() if sep else len(body)
            part, offset = body[cursor:end], list_start + cursor
            cursor = sep.end() if sep else len(body)
            item = part.strip().strip(".")
            if not item:
                continue
            m = _TITLE_START.match(item)
            if m:
                title = _canonical_title(m.group("title"))
                item = item[m.end() :].strip()
                if not item:
                    continue
            if title is None:
                continue  # a name with no title is never taken (privacy)
            if _STAFF_WORDS.search(item):
                continue
            nm = _FULL_NAME.match(_SUFFIX.sub("", item))
            if not nm:
                continue
            name = nm.group("name")
            key = name_key(name)
            if key and key not in out:
                out[key] = RollCallMember(
                    name, key, title, "minutes", part.strip(), offset
                )
    return list(out.values())


def from_transcript(text: str) -> list[RollCallMember]:
    """Members a clerk calls by title and name who answer "here" or "present"."""
    out: dict[str, RollCallMember] = {}
    for m in _ROLL.finditer(text or ""):
        nm = _SURNAME.match(m.group("name"))
        if not nm:
            continue
        name = nm.group("name")
        key = name_key(name)
        if key and key not in out:
            out[key] = RollCallMember(
                name,
                key,
                _canonical_title(m.group("title")),
                "transcript",
                m.group(0),
                m.start(),
            )
    return list(out.values())
