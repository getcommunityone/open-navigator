"""Parks, venues and events named in a meeting turn (#3362). Pure functions; no I/O and no model.

``subject_spans(text)`` finds the names and gives each a ``subject_kind``:

* ``park``: a named park, plaza, square, greenway, beach, preserve or fairgrounds' grounds ("Snow Hinton Park",
  "Government Plaza", "University Beach").
* ``venue``: an amphitheater, arena, stadium, coliseum, civic or convention center ("Red Rocks Amphitheatre",
  "Mercedes-Benz Amphitheater").
* ``event``: a festival or fest, a parade, a concert series named "Live at the ..." or "Holidays on the ...", or a
  named "... Cup" ("Druid City Arts Festival", "Kentuck Festival of the Arts", "Live at the Plaza", "Mayor's Cup").

``subject_key(name)`` folds spelling variants that differ only in case, a leading "the", "Amphitheatre"/"Theatre"
spellings or punctuation, so one subject's mentions group together. Variants that differ in words (a mis-heard
"Benz Amphitheater") are merged by the tracked-subject list (#3256), not here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from llm.mentions.patterns import LEAD_STOP, trim_lead

SUBJECT_KINDS: tuple[str, ...] = ("park", "venue", "event")

_WORD = r"[A-Z][A-Za-z0-9'’\-]*"
_NAME = rf"{_WORD}(?:\s+{_WORD}){{0,3}}"

PARK_WORDS = r"Park|Plaza|Square|Greenway|Beach|Preserve|Gardens|Botanical Garden|Riverwalk|Commons"
VENUE_WORDS = (
    r"Amphitheater|Amphitheatre|Arena|Stadium|Coliseum|Colosseum|Civic Center|Convention Center|Event Center|"
    r"Events Center|Performing Arts Center|Bandshell|Pavilion|Fairgrounds|Ballpark|Speedway"
)
# Words that look like a park word but name something else ("Industrial Park", "Business Park", "Trailer Park").
_NOT_PARK_LEAD = re.compile(
    r"(?:Industrial|Business|Office|Technology|Tech|Research|Trailer|Mobile Home|RV)$"
)

PARK_RE = re.compile(rf"\b(?P<name>{_NAME})\s+(?P<kind>{PARK_WORDS})\b")
VENUE_RE = re.compile(rf"\b(?P<name>{_NAME})\s+(?P<kind>{VENUE_WORDS})\b")
FESTIVAL_RE = re.compile(
    rf"\b(?P<name>{_NAME})\s+(?P<kind>Festival|Fest|Parade|Jubilee|Fair|Cup)"
    rf"(?P<tail>\s+of\s+(?:the\s+)?{_WORD}(?:\s+{_WORD}){{0,2}})?\b"
)
SERIES_RE = re.compile(
    rf"\b(?:Live\s+(?:at|on|in)|Holidays?\s+(?:on|at|in))\s+the\s+{_NAME}\b"
)


@dataclass(frozen=True)
class SubjectSpan:
    start: int
    end: int
    text: str
    subject_kind: str  # park | venue | event


def _overlaps(a: SubjectSpan, b: SubjectSpan) -> bool:
    return a.start < b.end and b.start < a.end


def _named(m: re.Match[str]) -> tuple[str, int] | None:
    name, start = trim_lead(m.group("name"), m.start("name"))
    if not name or name.lower() in LEAD_STOP:
        return None
    return name, start


def subject_spans(text: str) -> list[SubjectSpan]:
    """Park, venue and event names in ``text``, longest first on an overlap, in text order."""
    found: list[
        tuple[int, SubjectSpan]
    ] = []  # (priority, span); lower priority wins an overlap
    for m in SERIES_RE.finditer(text):
        found.append((0, SubjectSpan(m.start(), m.end(), m.group(0), "event")))
    for m in FESTIVAL_RE.finditer(text):
        got = _named(m)
        if got is None:
            continue
        _, start = got
        found.append((1, SubjectSpan(start, m.end(), text[start : m.end()], "event")))
    for m in VENUE_RE.finditer(text):
        got = _named(m)
        if got is None:
            continue
        _, start = got
        found.append((2, SubjectSpan(start, m.end(), text[start : m.end()], "venue")))
    for m in PARK_RE.finditer(text):
        got = _named(m)
        if got is None:
            continue
        name, start = got
        if _NOT_PARK_LEAD.search(name):
            continue
        found.append((3, SubjectSpan(start, m.end(), text[start : m.end()], "park")))

    found.sort(key=lambda p: (p[0], -(p[1].end - p[1].start), p[1].start))
    kept: list[SubjectSpan] = []
    for _, span in found:
        if not any(_overlaps(span, k) for k in kept):
            kept.append(span)
    return sorted(kept, key=lambda s: s.start)


_SPELLING = (
    (re.compile(r"\bamphitheatre\b"), "amphitheater"),
    (re.compile(r"\btheatre\b"), "theater"),
    (re.compile(r"\bcentre\b"), "center"),
    (re.compile(r"\bmt\.?\s"), "mount "),
    (re.compile(r"\bst\.?\s"), "saint "),
)


def subject_key(name: str) -> str:
    """A grouping key for one subject's spellings: lower case, no leading "the", US spellings, no punctuation."""
    s = (name or "").lower().replace("’", "'")
    s = re.sub(r"^the\s+", "", s.strip())
    for pat, repl in _SPELLING:
        s = pat.sub(repl, s)
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    s = s.replace("'", "")
    return re.sub(r"\s+", " ", s).strip()
