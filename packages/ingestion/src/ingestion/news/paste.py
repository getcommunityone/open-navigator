"""Parse a Google News results page a person copied and pasted (#3199).

A person runs the Google News search themselves and pastes the page text into ``/admin/news-refresh``. Nothing here
fetches Google or any other site: this module only reads the text it is given.

The page text looks like this, one story per block, blocks split by blank lines::

    data centers alabama            <- the search box (skipped)
    AI Mode / All / Images / ...    <- Google's tabs (skipped)

    AL.com                          <- publisher
    'Far from the finish line': ... <- headline
    Breland Companies wants ...     <- snippet (one or more lines)
    .                               <- a lone dot (dropped)
    1 hour ago                      <- age: relative ("3 weeks ago") or a date ("Dec 3, 2025")

A story ends at its age line. A block with no age line is skipped, except the last one: a paste often ends part way
through a story, so a last block with a publisher and a headline is kept with no date and a note saying so. Any line
that is not part of a story is returned in ``skipped_lines``; nothing is guessed.

Places are matched by code rules (``match_place``): a county, city or town of the chosen state, named in the headline
(first) or the snippet, becomes the story's place. No AI.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import quote_plus

# Google's tab and tool labels above the results. Compared case-insensitively, whole line.
NAV_LINES = frozenset(
    s.lower()
    for s in (
        "AI Mode",
        "All",
        "Images",
        "News",
        "Maps",
        "Forums",
        "Videos",
        "Short videos",
        "Shopping",
        "Books",
        "Web",
        "Flights",
        "Finance",
        "More",
        "Tools",
        "Search tools",
        "Any time",
        "Past hour",
        "Past 24 hours",
        "Past week",
        "Past month",
        "Past year",
        "Archives",
        "Sorted by relevance",
        "Sort by relevance",
        "Sort by date",
        "All results",
        "Verbatim",
        "Recent",
        "Clear",
        "Feedback",
        "Next",
        "Previous",
    )
)

# A line that is only punctuation: Google's "." or "·" between the snippet and the age.
_PUNCT_ONLY_RE = re.compile(r"^[\s.·•|–—-]*$")

_UNIT_DAYS = {
    "sec": 0,
    "second": 0,
    "min": 0,
    "minute": 0,
    "hour": 0,
    "hr": 0,
    "day": 1,
    "week": 7,
    "wk": 7,
    "month": 30,
    "mo": 30,
    "year": 365,
    "yr": 365,
}
_UNIT_SECONDS = {
    "sec": 1,
    "second": 1,
    "min": 60,
    "minute": 60,
    "hour": 3600,
    "hr": 3600,
}

_RELATIVE_RE = re.compile(
    r"^(?P<n>\d{1,3}|an?|one)\s+(?P<unit>secs?|seconds?|mins?|minutes?|hours?|hrs?|days?|weeks?|wks?|months?|mos?|years?|yrs?)\s+ago$",
    re.IGNORECASE,
)
_MONTHS = {
    m: i + 1
    for i, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        )
    )
    for m in names
}
_MDY_RE = re.compile(r"^(?P<mon>[A-Za-z]{3,9})\.?\s+(?P<d>\d{1,2}),?\s+(?P<y>\d{4})$")
_DMY_RE = re.compile(r"^(?P<d>\d{1,2})\s+(?P<mon>[A-Za-z]{3,9})\.?,?\s+(?P<y>\d{4})$")
_ISO_RE = re.compile(r"^(?P<y>\d{4})-(?P<m>\d{1,2})-(?P<d>\d{1,2})$")
_US_RE = re.compile(r"^(?P<m>\d{1,2})/(?P<d>\d{1,2})/(?P<y>\d{4})$")

# Precision of story_at: "about" for a relative age (counted back from the paste), "day" for a printed date.
PRECISION_ABOUT = "about"
PRECISION_DAY = "day"

NOTE_NO_DATE = "No date in the paste: the story looks cut off at the end, so it is kept with no date."


@dataclass(frozen=True)
class StoryAge:
    story_at: datetime
    precision: str


def parse_age(line: str, pasted_at: datetime) -> StoryAge | None:
    """The story's time from its age line, or None when the line is not an age.

    A relative age ("1 hour ago", "3 weeks ago", "yesterday") counts back from ``pasted_at`` and is ``about``; a
    printed date ("Dec 3, 2025", "3 Dec 2025", "2025-12-03", "12/3/2025") is that day at 00:00 UTC, precision ``day``.
    """
    s = line.strip()
    if not s:
        return None
    low = s.lower()
    if low == "yesterday":
        return StoryAge(pasted_at - timedelta(days=1), PRECISION_ABOUT)
    if low in ("today", "just now"):
        return StoryAge(pasted_at, PRECISION_ABOUT)
    m = _RELATIVE_RE.match(s)
    if m:
        raw_n = m.group("n").lower()
        n = 1 if raw_n in ("a", "an", "one") else int(raw_n)
        unit = m.group("unit").lower().rstrip("s") or "s"
        if unit in _UNIT_SECONDS:
            return StoryAge(
                pasted_at - timedelta(seconds=n * _UNIT_SECONDS[unit]), PRECISION_ABOUT
            )
        return StoryAge(
            pasted_at - timedelta(days=n * _UNIT_DAYS[unit]), PRECISION_ABOUT
        )
    for rx in (_MDY_RE, _DMY_RE):
        m = rx.match(s)
        if m:
            mon = _MONTHS.get(m.group("mon").lower())
            if mon:
                return _day(int(m.group("y")), mon, int(m.group("d")))
            return None
    for rx in (_ISO_RE, _US_RE):
        m = rx.match(s)
        if m:
            return _day(int(m.group("y")), int(m.group("m")), int(m.group("d")))
    return None


def _day(y: int, m: int, d: int) -> StoryAge | None:
    try:
        return StoryAge(datetime(y, m, d, tzinfo=UTC), PRECISION_DAY)
    except ValueError:
        return None


@dataclass
class PastedStory:
    publisher: str
    title: str
    snippet: str | None
    age_text: str | None
    story_at: datetime | None
    story_at_precision: str | None
    position: int
    notes: list[str] = field(default_factory=list)


@dataclass
class ParsedPaste:
    stories: list[PastedStory]
    skipped_lines: list[str]


def _blocks(lines: list[str]) -> list[list[tuple[int, str]]]:
    """Blank-line-separated blocks of (line index, stripped line); an empty string ends a block."""
    out: list[list[tuple[int, str]]] = []
    cur: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        if line.strip():
            cur.append((i, line.strip()))
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _story_from(lines: list[str]) -> tuple[str, str, str | None] | None:
    """(publisher, title, snippet) from a story block's lines, after nav and punctuation lines are dropped."""
    if len(lines) < 2:
        return None
    publisher, title = lines[0], lines[1]
    snippet = " ".join(lines[2:]).strip() or None
    return publisher, title, snippet


def parse_paste(text: str, pasted_at: datetime | None = None) -> ParsedPaste:
    """Stories from a pasted Google News page, in page order. See the module docstring for the rules."""
    pasted_at = pasted_at or datetime.now(UTC)
    raw_lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    skipped: list[str] = []

    # Chunks end at an age line; within a chunk, the last blank-line block is the story and anything before it
    # (the search box, Google's tabs, stray text) is skipped.
    chunks: list[tuple[list[str], str | None, StoryAge | None]] = []
    cur: list[str] = []
    for line in raw_lines:
        s = line.strip()
        age = parse_age(s, pasted_at) if s else None
        if age is not None:
            chunks.append((cur, s, age))
            cur = []
        else:
            cur.append(line)
    tail = cur

    stories: list[PastedStory] = []

    def take(
        chunk_lines: list[str],
        age_text: str | None,
        age: StoryAge | None,
        is_tail: bool,
    ) -> None:
        kept: list[str] = []
        dropped: list[tuple[int, str]] = []
        for i, line in enumerate(chunk_lines):
            s = line.strip()
            if s and s.lower() in NAV_LINES:
                dropped.append((i, s))
                kept.append("")  # a nav line also ends a block
            elif s and _PUNCT_ONLY_RE.match(s):
                kept.append("")
            else:
                kept.append(line)
        blocks = _blocks(kept)
        last = blocks[-1] if blocks else []
        parts = _story_from([t for _, t in last])
        if parts is None:
            dropped.extend(last)
        for b in blocks[:-1]:
            dropped.extend(b)
        skipped.extend(t for _, t in sorted(dropped))
        if parts is None:
            if age_text:
                skipped.append(age_text)
            return
        publisher, title, snippet = parts
        story = PastedStory(
            publisher=publisher,
            title=title,
            snippet=snippet,
            age_text=age_text,
            story_at=age.story_at if age else None,
            story_at_precision=age.precision if age else None,
            position=len(stories) + 1,
        )
        if is_tail:
            story.notes.append(NOTE_NO_DATE)
        stories.append(story)

    for chunk_lines, age_text, age in chunks:
        take(chunk_lines, age_text, age, is_tail=False)
    if any(line.strip() for line in tail):
        take(tail, None, None, is_tail=True)
    return ParsedPaste(stories=stories, skipped_lines=skipped)


# --- Places ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    name: str
    jurisdiction_type: str  # county, city or town


@dataclass(frozen=True)
class PlaceMatch:
    jurisdiction_id: str
    name: str
    matched_text: str
    field: str  # "title" or "snippet"


# A place name followed by one of these words names an institution, a team or a unit, not the place:
# "Tuskegee Airmen", "Auburn University", "Auburn football games".
NOT_PLACE_NEXT_WORDS = frozenset(
    (
        "airmen",
        "university",
        "college",
        "institute",
        "football",
        "basketball",
        "baseball",
        "softball",
        "athletics",
        "tigers",
        "game",
        "games",
        "team",
        "fans",
        # A common word that is also a place name: "Mobile phone towers", "Florence home sales".
        "phone",
        "phones",
        "home",
        "homes",
        "app",
        "apps",
        "device",
        "devices",
        "county",  # "Opelika County" is not the city of Opelika; a county is matched by its full name
        "parish",
        "borough",
    )
)

# A dateline at the start of a snippet ("HUNTSVILLE, Ala. — ...") says where the reporter filed from, not what the
# story is about, so it is not read for places.
_DATELINE_RE = re.compile(
    r"^[A-Z][A-Z .'\-]+,\s+[A-Z][A-Za-z.]*\.?\s*(\([^)]*\)\s*)?[—–-]+\s*"
)

_NEXT_WORD_RE = re.compile(r"\s+([A-Za-z]+)")


class PlaceIndex:
    """A state's counties, cities and towns, for whole-word, case-sensitive name matching.

    A name shared by two places of the state is dropped from the index: the match would be a guess.
    """

    def __init__(self, places: list[Place]):
        by_name: dict[str, list[Place]] = {}
        for p in places:
            name = (p.name or "").strip()
            if len(name) < 3:
                continue
            by_name.setdefault(name, []).append(p)
        self.ambiguous = sorted(
            n for n, ps in by_name.items() if len({p.jurisdiction_id for p in ps}) > 1
        )
        self.by_name = {
            n: ps[0]
            for n, ps in by_name.items()
            if len({p.jurisdiction_id for p in ps}) == 1
        }
        names = sorted(self.by_name, key=len, reverse=True)
        self._re = (
            re.compile(
                r"(?<![\w-])(" + "|".join(re.escape(n) for n in names) + r")(?![\w-])"
            )
            if names
            else None
        )

    def find(self, text: str | None) -> list[tuple[int, str, Place]]:
        """(position, matched text, place) for every place named in ``text``, in order."""
        if not text or self._re is None:
            return []
        out = []
        for m in self._re.finditer(text):
            name = m.group(1)
            nxt = _NEXT_WORD_RE.match(text, m.end())
            if nxt and nxt.group(1).lower() in NOT_PLACE_NEXT_WORDS:
                continue
            out.append((m.start(), name, self.by_name[name]))
        return out


def match_place(
    title: str, snippet: str | None, index: PlaceIndex
) -> PlaceMatch | None:
    """The place a story is about: the first place named in the headline, else the first in the snippet (after any
    dateline). None when neither names one; the story is then state-level."""
    for field_name, text in (
        ("title", title),
        ("snippet", _DATELINE_RE.sub("", snippet or "", count=1)),
    ):
        hits = index.find(text)
        if hits:
            _, matched, place = hits[0]
            return PlaceMatch(place.jurisdiction_id, place.name, matched, field_name)
    return None


# --- Keys and links -------------------------------------------------------------------------------------------------


def normalise_headline(title: str) -> str:
    """Lowercase words only, single-spaced: the de-duplication key's headline part (as news_story's dbt model)."""
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def normalise_publisher(publisher: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (publisher or "").lower()).strip()


def paste_story_id(topic_slug: str, publisher: str | None, title: str) -> str:
    """md5(topic | publisher | headline), both normalised: the same story pasted twice keeps one row."""
    key = f"{topic_slug}|{normalise_publisher(publisher)}|{normalise_headline(title)}"
    return hashlib.md5(key.encode("utf-8")).hexdigest()


def headline_search_url(title: str) -> str:
    """A Google search for the exact headline, for the reader to click. Never the article itself (url_kind 'search')."""
    return "https://www.google.com/search?q=" + quote_plus(f'"{title.strip()}"')


def news_search_url(query: str) -> str:
    """The Google News search the person opens themselves. Our server never requests it."""
    return "https://www.google.com/search?tbm=nws&q=" + quote_plus(query.strip())


def topic_keyword(title: str, keywords: list[str]) -> str | None:
    """The longest topic keyword found in the headline (whole word or phrase, any case), as the headline spells it."""
    for kw in sorted(
        (k.strip() for k in keywords if k and k.strip()), key=len, reverse=True
    ):
        m = re.search(
            r"(?<!\w)" + re.escape(kw) + r"(?!\w)", title or "", re.IGNORECASE
        )
        if m:
            return m.group(0)
    return None
