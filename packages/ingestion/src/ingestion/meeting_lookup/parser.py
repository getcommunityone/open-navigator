"""Parse a pasted Google AI Mode answer into meeting mentions, by code rules only (#3422).

Two shapes are read:
  * the asked-for lines ``Q<n> | place | body | date (YYYY-MM-DD) | link`` (the ``Q<n> |`` is optional: the older
    per-question form has only ``place | body | date | link``);
  * free prose bullets such as ``Montgomery City Council & County Commission Meetings (October-December 2026): ...``
    (a place, one or more bodies, a date or month range; a full date or month later in the bullet that sits next to
    a body names that body's meeting).
A line that fits neither is returned in ``unparsed``. Nothing is guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}
_MONTH_RE = "|".join(MONTHS)
_DASH = r"\s*[-‐-―]+\s*|\s+to\s+"

# Longest first, so "County Board of Commissioners" wins over "County".
BODY_WORDS = (
    "Board of County Commissioners",
    "County Board of Commissioners",
    "Board of Commissioners",
    "Board of Education",
    "Board of Supervisors",
    "Board of Aldermen",
    "Board of Selectmen",
    "Board of Trustees",
    "Planning Commission",
    "Zoning Board of Adjustment",
    "Zoning Board",
    "County Commission",
    "City Commission",
    "City Council",
    "Town Council",
    "Town Board",
    "Village Board",
    "Borough Council",
    "Common Council",
    "Metro Council",
    "School Board",
    "Board Of Directors",
    "County Council",
    "Council",
    "Commission",
)
_BODY_RE = re.compile(
    r"\b(" + "|".join(re.escape(b) for b in BODY_WORDS) + r")\b", re.IGNORECASE
)
_FULL_DATE = re.compile(
    rf"\b({_MONTH_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", re.IGNORECASE
)
_MONTH_YEAR = re.compile(rf"\b({_MONTH_RE})\s+(20\d\d)\b", re.IGNORECASE)
_MONTH_RANGE = re.compile(
    rf"\b({_MONTH_RE})(?:{_DASH})({_MONTH_RE})\s+(20\d\d)\b", re.IGNORECASE
)
_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
_URL = re.compile(r"https?://[^\s)\]>|]+")
_BULLET = re.compile(r"^\s*(?:[•●▪*\-–]+|\d{1,2}[.)])\s*")


@dataclass(frozen=True)
class Mention:
    place_text: str
    body_text: str | None
    date_from: date | None
    date_to: date | None  # equal to date_from for a single day
    date_text: str | None
    link: str | None
    source_line: str
    q: int | None = None  # the Q<n> a per-topic line starts with, else None

    @property
    def is_range(self) -> bool:
        return self.date_from is not None and self.date_to != self.date_from


@dataclass
class ParseResult:
    mentions: list[Mention] = field(default_factory=list)
    unparsed: list[str] = field(default_factory=list)


def _month_end(y: int, m: int) -> date:
    return (date(y + (m == 12), m % 12 + 1, 1)) - timedelta(days=1)


def parse_date(text: str) -> tuple[date | None, date | None]:
    """(from, to) for ISO date, 'Month D, YYYY', 'Month YYYY' or 'Month-Month YYYY'; (None, None) otherwise."""
    t = text or ""
    if m := _ISO.search(t):
        try:
            d = date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None, None
        return d, d
    if m := _FULL_DATE.search(t):
        try:
            d = date(int(m[3]), MONTHS[m[1].lower()], int(m[2]))
        except ValueError:
            return None, None
        return d, d
    if m := _MONTH_RANGE.search(t):
        a, b, y = MONTHS[m[1].lower()], MONTHS[m[2].lower()], int(m[3])
        if a <= b:
            return date(y, a, 1), _month_end(y, b)
        return None, None
    if m := _MONTH_YEAR.search(t):
        mo, y = MONTHS[m[1].lower()], int(m[2])
        return date(y, mo, 1), _month_end(y, mo)
    return None, None


_PAREN_URL = re.compile(r"\s*\(\s*https?://[^)]*\)", re.IGNORECASE)


def strip_urls(s: str | None) -> str | None:
    """Drop a parenthesised URL, e.g. ``Mobile, AL (https://www.google.com/search?kgmid=%2Fm%2F058cm)`` (#3426)."""
    if s is None:
        return None
    return _PAREN_URL.sub("", s)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (strip_urls(s) or "").replace("*", "")).strip(" \t-:;,.")


def _link(s: str) -> str | None:
    m = re.search(r"\]\((https?://[^)\s]+)\)", s) or _URL.search(s)
    return (m.group(1) if m.re.groups else m.group(0)) if m else None


_Q_CELL = re.compile(r"^\W*Q(\d{1,2})\W*$", re.IGNORECASE)
_Q_PREFIX = re.compile(r"^\W*Q(\d{1,2})\s*[:.)\-]\s*(?=\S)", re.IGNORECASE)


def _split_q(cells: list[str]) -> tuple[int | None, list[str]]:
    """``Q2 | place | ...`` or ``Q2: place | ...``: the question number and the cells after it."""
    if m := _Q_CELL.match(cells[0]):
        return int(m[1]), cells[1:]
    if m := _Q_PREFIX.match(cells[0]):
        return int(m[1]), [cells[0][m.end() :], *cells[1:]]
    return None, cells


def _parse_pipe(line: str) -> Mention | None:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    q, cells = _split_q(cells)
    if len(cells) < 3:
        return None
    place = _clean(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cells[0]))
    body = _clean(cells[1]) or None
    d_from, d_to = parse_date(strip_urls(cells[2]) or "")
    if not place or d_from is None:
        return None
    return Mention(
        place,
        body,
        d_from,
        d_to,
        _clean(cells[2]),
        _link(" ".join(cells[3:])),
        line.strip(),
        q,
    )


def _is_pipe_header(line: str) -> bool:
    low = line.lower()
    return bool(re.fullmatch(r"[\s|:\-]+", line)) or (
        low.count("|") >= 2 and "place" in low and "body" in low
    )


def _bodies_in(head: str) -> list[tuple[str, int, int]]:
    return [(m.group(1), m.start(), m.end()) for m in _BODY_RE.finditer(head)]


def _body_date(body: str, rest: str) -> tuple[date | None, date | None, str | None]:
    """A date written next to the body in the rest of the bullet: 'County Commission (unanimously on December 1,
    2026)' or 'City Council (in November 2026)'. Looks only at the 70 characters after the body's name."""
    for m in re.finditer(re.escape(body), rest, re.IGNORECASE):
        window = rest[m.end() : m.end() + 70]
        window = re.split(
            r"\b(?:and|both)\b[^()]*(?:Council|Commission|Board)", window, maxsplit=1
        )[0]
        d_from, d_to = parse_date(window)
        if d_from is not None:
            return d_from, d_to, _clean(window.split(")")[0]).strip("( ")
    return None, None, None


def _parse_prose(line: str) -> list[Mention]:
    q = None
    if m := _Q_PREFIX.match(line):
        q, line = int(m[1]), line[m.end() :]
    text = _BULLET.sub("", line.strip())
    head, _, rest = text.partition(":")
    if not rest:
        head, rest = text, ""
    head_date = re.search(r"\(([^)]*)\)", head)
    bodies = _bodies_in(head)
    if not bodies:
        return []
    first = bodies[0][1]
    place = _clean(re.sub(r"\([^)]*\)", "", head[:first]))
    place = re.sub(r"^(?:the|both|city of|town of)\s+", "", place, flags=re.IGNORECASE)
    if not place or len(place.split()) > 4 or not place[0].isupper():
        return []
    h_from, h_to = parse_date(head_date.group(1)) if head_date else (None, None)
    h_text = _clean(head_date.group(1)) if head_date else None
    out: list[Mention] = []
    seen: set[str] = set()
    for body, _s, _e in bodies:
        # "City Council & County Commission": the lone word "Council"/"Commission" repeats a longer body: skip it
        if any(
            body.lower() != b.lower() and body.lower() in b.lower() for b, *_ in bodies
        ):
            continue
        # "City Council" is one body, but "Montgomery City Council": the place never repeats in the body
        key = body.lower()
        if key in seen:
            continue
        seen.add(key)
        d_from, d_to, d_text = _body_date(body, rest)
        if d_from is None:
            d_from, d_to, d_text = h_from, h_to, h_text
        out.append(
            Mention(
                place,
                _clean(body),
                d_from,
                d_to,
                d_text,
                _link(text),
                line.strip(),
                q,
            )
        )
    return out


def parse_answer(text: str) -> ParseResult:
    """Every meeting mention in the paste, and every non-blank line that could not be read (nothing is guessed)."""
    res = ParseResult()
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or _is_pipe_header(line):
            continue
        if "|" in line:
            m = _parse_pipe(line)
            if m:
                res.mentions.append(m)
            else:
                res.unparsed.append(line)
            continue
        found = _parse_prose(line)
        if found:
            res.mentions.extend(found)
        else:
            res.unparsed.append(line)
    return res
