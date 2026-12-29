"""Free first step (#4321): pick the transcript lines that may name an organization, a leader or a place (#5463).

Most of a meeting names nobody. Each name is sent with the first lines that mention it, so a long meeting stays short.
Pure functions; no I/O."""

# ruff: noqa: SIM905  (word lists read better as text)
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from llm.mentions.patterns import BRAND_RE, LEAD_STOP, ORG_RE

MAX_CHARS = 26_000  # about 6,500 tokens a meeting, asked in parts
PART_CHARS = 9_000  # a long list of lines in one question makes the model skip names
MAX_LINE = 330
LINES_PER_NAME = 2

_W = r"(?:[A-Z][a-zA-Z'’\-]+|[A-Z]\.|[A-Z]{2,})"
RUN_RE = re.compile(rf"\b{_W}(?:\s+(?:of|and|the|for|&|de|la)(?:\s+the)?\s+{_W}|\s+{_W})+")
ACRONYM_RE = re.compile(r"\b[A-Z]{3,6}\b")
POLITICAL_RE = re.compile(
    r"\b(?:Governor|Gov\.|Lieutenant Governor|Attorney General|Secretary of State|Senator|Sen\.|Congress(?:man|woman|member|person)|"
    r"U\.?S\.? Representative|State Representative|Representative|Assembly(?:man|woman|member)|Delegate|"
    r"President (?:Trump|Biden|Obama|Bush|Clinton|Carter|Reagan)|Vice President [A-Z])"
)
BUSINESS_RE = re.compile(
    r"\b(?:CEO|CFO|COO|chief executive|chief operating officer|(?:co-)?owner of|(?:co-)?founder|"
    r"president and CEO|managing (?:partner|director)|general manager|executive director|developer (?:of|is|,)|president of)\b"
)
_OWN_BODY = re.compile(  # the place's own members and staff are speakers, not outside leaders
    r"(?:Vice |Deputy )?(?:Mayor|Chair\w*|Council\s?\w*|Councill?or|Alder\w*|Commissioner|Supervisor|Trustee|Member|Madam|"
    r"Mr|Mrs|Ms|Miss|Dr|Director|Chief|Attorney|Manager|Clerk|Officer|Captain|Lieutenant|Sergeant)\.?\s+$"
)
_GENERIC = frozenset(
  (
    "act ada adu adus affairs afternoon agenda aldermen allegiance america american americans and april attorney "
    "august avenue bill board borough boulevard but ceo ceqa cfo chair chairman chairperson chairwoman chief "
    "christmas cip city clerk code comment comments commission commissioner commissioners committee community "
    "council councilman councilmember councilor councilwoman county covid day december department director "
    "district downtown dr drive east english eta evening faq february first for friday fte fund fyi general gis "
    "god good he hearing highway human hvac i i'm inc independence item january july june labor lane llc madam "
    "main manager march may mayor meeting member members memorial miss monday morning motion mr mrs ms new no "
    "north november october of okay old order ordinance pdf phase plan planning pledge president pro public "
    "republic resolution resources rfp rfq road robert robert's roberts route rules safety saturday school "
    "second section selectmen sepa september seqra service services session she sir so south spanish state "
    "states street sunday supervisor supervisors tbd tem thank thanks thanksgiving the they third thursday tif "
    "town township trustees tuesday uh um united usa veterans vice village ward we wednesday west works workshop "
    "year yes you zoning zoom parks recreation rec finance police fire engineering utilities building water sewer and"
  ).split()
)
_FILLER = LEAD_STOP | frozenset(
    "dear hey hello hi during since after before until while because not is are was be just like go see let's i'm i'll i've "
    "id im ill ive it's that's there's we're we've you're again sorry excuse yeah yep mhm miss".split()
)
_OWN_FIRST = re.compile(
    r"^(?:(?:vice|deputy|assistant) )?(?:mayor|chair\w*|council\w*|councill?or|alder\w*|commissioner|supervisor|trustee|member|"
    r"chief|captain|lieutenant|sergeant|officer|sheriff|director|attorney|manager|clerk|judge|superintendent) (?!of\b)",
    re.IGNORECASE,
)
_PLACE_END = re.compile(
    r"\b(?:Street|Road|Avenue|Drive|Lane|Boulevard|Highway|Parkway|Court|Circle|Place|Way|Creek|River|Lake|Trail|Park|"
    r"City|County|Town|Township|Village|Plan|Act|Code|Zone|District|Committee|Commission|Council|Fund|Day|Week|Month)$"
)


# Said in any case, so a lowercase or LocalView line still counts.
_HOUSE_RE = re.compile(
    r"(?i)\b\d{1,6}\s+(?:[\w'’.]+\s+){1,4}?(?:street|road|avenue|drive|lane|court|way|boulevard|circle|highway|parkway|pike)\b"
)
_NAMED_SPOT = re.compile(
    r"\b[A-Z][\w'’\-]+(?:\s+[A-Z][\w'’\-]+){0,3}\s+(?:Street|Road|Avenue|Drive|Lane|Boulevard|Highway|Parkway|Court|Circle|Way|"
    r"Creek|River|Lake|Trail|Park|Plaza|Mall|Center|School|Library|Church|Hospital|Airport|Bridge)\b"
)


def is_lowercase(text: str) -> bool:
    """Captions with no capital letters, which the capital-letter rules can't read (28% of LocalView, #5463)."""
    letters = re.findall(r"[A-Za-z]", text[:8000])
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) < 0.01


def from_text(text: str, size: int = 120) -> list[dict[str, Any]]:
    """Pieces of a transcript saved with no timing (LocalView): sentences, or runs of words. No start second."""
    out: list[str] = []
    for word in (text or "").split():
        if out and len(out[-1]) < size and not re.search(r"[.?!]$", out[-1]):
            out[-1] += " " + word
        else:
            out.append(word)
    return [{"text": x} for x in out]


@dataclass(frozen=True)
class Line:
    number: int
    start: int | None
    speaker: Any
    text: str


def to_lines(segments: Iterable[Any]) -> list[Line]:
    """Segments joined into sentences, one voice each, with the second each one starts."""
    out: list[Line] = []
    text, start, who = "", None, None
    for seg in segments or []:
        if not isinstance(seg, dict) or not (seg.get("text") or "").strip():
            continue
        piece = re.sub(r"\s+", " ", seg["text"]).strip()
        if text and (seg.get("speaker") != who or len(text) > MAX_LINE or re.search(r"[.?!]$", text) and len(text) > 60):
            out.append(Line(len(out) + 1, start, who, text))
            text = ""
        if not text:
            start = None if seg.get("start") is None else int(seg["start"])
            who = seg.get("speaker")
        text = f"{text} {piece}".strip()
    if text:
        out.append(Line(len(out) + 1, start, who, text))
    return out


def key(name: str) -> str:
    return re.sub(r"^the ", "", re.sub(r"[^a-z0-9& ]+", "", name.lower())).strip()


def generic(name: str) -> bool:
    """True when every word is an everyday meeting word ("City Council", "Public Works Department")."""
    return all(w in _GENERIC for w in re.findall(r"[a-z']+", name.lower().replace("’", "'")))


def trim(name: str) -> str:
    """Drop sentence starters: "And the Friends of the Library" -> "Friends of the Library"."""
    words = name.split()
    while words and words[0].lower().replace("’", "'").strip(".,") in _FILLER:
        words.pop(0)
    return " ".join(words)


def names_in(text: str) -> dict[str, int]:
    """Possible names in one line -> weight. 3: an organization word or brand, 2: a leader's title, 1: capitals alone."""
    out: dict[str, int] = {}
    for m in [*ORG_RE.finditer(text), *BRAND_RE.finditer(text)]:
        if not generic(m[0]):
            out[key(m[0])] = 3
    for m in [*POLITICAL_RE.finditer(text), *BUSINESS_RE.finditer(text)]:
        out[key(text[m.start() : m.end() + 24])] = 2
    for m in [*RUN_RE.finditer(text), *ACRONYM_RE.finditer(text)]:
        name = trim(m[0])
        if generic(name) or _OWN_FIRST.match(name) or _OWN_BODY.search(text[max(0, m.start() - 30) : m.start()]):
            continue
        if _PLACE_END.search(name) or (" " not in name and not (name.isupper() and len(name) > 2)):
            continue
        out.setdefault(key(name), 1)
    for m in _HOUSE_RE.finditer(text):
        out[key(m[0])] = 3
    for m in _NAMED_SPOT.finditer(text):
        name = trim(m[0])
        if not generic(name):
            out.setdefault(key(name), 2)
    return {k: v for k, v in out.items() if len(k) > 2}


def pick(lines: list[Line], skip: Iterable[str] = (), max_chars: int = MAX_CHARS) -> list[Line]:
    """The lines worth sending: the first two for each name, the likeliest names first. ``skip``: surnames of voices."""
    skip = {s.lower() for s in skip}
    seen: dict[str, int] = defaultdict(int)
    scored: list[tuple[int, int]] = []
    for i, line in enumerate(lines):
        best = 0
        for k, weight in names_in(line.text).items():
            if weight == 1 and k.split()[-1] in skip:
                continue
            seen[k] += 1
            if seen[k] <= LINES_PER_NAME:
                best = max(best, weight * 2 + (seen[k] == 1))
        if best:
            scored.append((best, i))
    keep, size = [], 0
    for _, i in sorted(scored, key=lambda t: (-t[0], t[1])):
        n = len(shorten(lines[i].text)) + 8
        if size + n > max_chars:
            continue
        keep.append(i)
        size += n
    return [lines[i] for i in sorted(keep)]


def shorten(text: str) -> str:
    """A long line as the stretch that names the most, so a name near its end is not cut off."""
    if len(text) <= MAX_LINE:
        return text
    spots = [m.start() for rx in (ORG_RE, BRAND_RE, POLITICAL_RE, BUSINESS_RE, RUN_RE, ACRONYM_RE) for m in rx.finditer(text)
             if not generic(trim(m[0]))]  # fmt: skip
    size = MAX_LINE + 120
    starts = [0, *(max(0, x - 60) for x in spots)]
    best = max(starts, key=lambda a: (sum(a <= x < a + size - 40 for x in spots), -a))
    if best:
        best = text.rfind(" ", 0, best) + 1
    end = len(text) if best + size >= len(text) else text.rfind(" ", best, best + size)
    return ("[...] " if best else "") + text[best:end] + (" [...]" if end < len(text) else "")


def parts(lines: list[Line], size: int = PART_CHARS) -> list[list[Line]]:
    """The picked lines in even parts of at most ``size`` characters, in order."""
    total = sum(len(shorten(x.text)) + 8 for x in lines)
    count = -(-total // size) or 1
    out: list[list[Line]] = [[] for _ in range(count)]
    used = 0
    for x in lines:
        out[min(count - 1, used * count // max(total, 1))].append(x)
        used += len(shorten(x.text)) + 8
    return [p for p in out if p]
