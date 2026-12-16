"""Apply the privacy rule for living people to an obituary notice before it is served (#3240, epic #3238).

Partner notices go live at once, so code applies the rule (AGENTS.md, "Privacy and data ethics") rather than a paid
model per page. ``redact(text, deceased_name)`` returns the text to serve and a list of flags for a moderator:

- The deceased's name is kept, in full, everywhere it appears (with a middle name or initial, a nickname in quotes or
  brackets, or a maiden name between the first name and the surname).
- Every other person's name becomes "First L.": "survived by his wife, Mary Smith" -> "survived by his wife, Mary S.".
  Multi-part surnames take their first letter ("Maria De La Cruz" -> "Maria D."), hyphenated ones too
  ("Ann Lee-Park" -> "Ann L."), and a generational suffix is dropped ("John Smith Jr." -> "John S.").
- Named lists of grandchildren and great-grandchildren become counts ("grandchildren Emma, Liam and Ava" ->
  "three grandchildren"), and a single named grandchild becomes "a grandson". A name marked as a minor ("Liam (age
  9)", "Liam, 9,") becomes "a child".
- A street address is removed unless it is the service venue (a sentence about the service, visitation, burial or
  memorial, or an address right after a church, chapel, funeral home, cemetery or hall).
- Flags: health words (``health``, including the cause of death), a church or faith word in a sentence about a living
  person (``religion``), a named minor (``minor``), a street named without a number outside the venue (``address``),
  and a survivor written as a name we couldn't place (``unsure``). Any flag puts the notice in front of a moderator.
  Excerpts are taken from the served text, so a flag never stores a name the text no longer shows.

How a name is found (no model, no network, no lookup about anyone): a capitalised known given name (the aggregate list
in ``given_names.py``) followed by one or more capitalised surname words, or any capitalised words right after a
relationship word ("wife", "son", "sister", "survived by" ...). A given name that is also an ordinary word or a month
("Grant", "Hope", "June", ``news_gate.ORDINARY_WORDS``) counts only when a surname follows it and it isn't a date
("June 3"). A name followed by an organisation or place word ("Grant County", "Hope Lutheran Church") is kept.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from core_lib.privacy.given_names import given_names
from core_lib.privacy.news_gate import ORDINARY_WORDS

FlagKind = Literal["health", "religion", "minor", "address", "unsure"]


@dataclass(frozen=True)
class PrivacyFlag:
    """Something the rules can't settle, for a moderator. ``excerpt`` is from the served text."""

    kind: FlagKind
    excerpt: str


@dataclass
class RedactResult:
    text: str
    flags: list[PrivacyFlag] = field(default_factory=list)


# --------------------------------------------------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------------------------------------------------

MONTHS = frozenset(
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
    ]
)
# Given names that are also ordinary words or months: a name only when a surname follows and it isn't a date.
AMBIGUOUS_GIVEN = (
    frozenset(ORDINARY_WORDS)
    | MONTHS
    | frozenset(
        [
            "grant",
            "hope",
            "june",
            "joy",
            "faith",
            "grace",
            "rose",
            "dawn",
            "summer",
            "autumn",
            "april",
            "may",
            "august",
            "mark",
            "will",
            "bill",
            "sue",
            "jack",
            "frank",
        ]
    )
)

# The word after a name that makes it an organisation's or a place's name, not a person's.
ENTITY_WORDS = frozenset(
    [
        "church",
        "chapel",
        "cathedral",
        "parish",
        "congregation",
        "temple",
        "synagogue",
        "mosque",
        "ministries",
        "ministry",
        "funeral",
        "home",
        "homes",
        "mortuary",
        "cemetery",
        "memorial",
        "gardens",
        "park",
        "hall",
        "center",
        "centre",
        "hospital",
        "hospice",
        "clinic",
        "school",
        "elementary",
        "academy",
        "college",
        "university",
        "library",
        "county",
        "borough",
        "township",
        "city",
        "town",
        "street",
        "st",
        "avenue",
        "ave",
        "road",
        "rd",
        "drive",
        "dr",
        "lane",
        "ln",
        "boulevard",
        "blvd",
        "highway",
        "hwy",
        "company",
        "co",
        "inc",
        "llc",
        "corporation",
        "foundation",
        "fund",
        "society",
        "club",
        "lodge",
        "post",
    ]
)

# Words that can sit inside a surname ("De La Cruz", "van der Berg", "St. James").
PARTICLES = frozenset(
    [
        "de",
        "del",
        "della",
        "der",
        "di",
        "da",
        "dos",
        "du",
        "la",
        "le",
        "van",
        "von",
        "st",
        "st.",
        "mac",
    ]
)
SUFFIXES = frozenset(["jr", "jr.", "sr", "sr.", "ii", "iii", "iv"])

# A relationship word: the capitalised words right after it are a person's name.
RELATION_RE = (
    r"(?:survived\s+by|preceded\s+in\s+death\s+by|predeceased\s+by|wife|husband|spouse|partner|widow|widower|son|sons|"
    r"daughter|daughters|children|child|brother|brothers|sister|sisters|siblings|mother|father|parents|niece|nieces|"
    r"nephew|nephews|cousin|cousins|aunt|uncle|fianc[ée]e?|companion|son-in-law|daughter-in-law|stepson|stepdaughter|"
    r"brother-in-law|sister-in-law|mother-in-law|father-in-law|friend)"
)
RELATION_WORDS = re.compile(r"\b" + RELATION_RE + r"\b", re.IGNORECASE)

GRAND_PLURAL = r"(?:great-?\s?)*(?:step-?)?grand(?:children|sons|daughters|kids)"
GRAND_SINGULAR = r"(?:great-?\s?)*(?:step-?)?grand(?:child|son|daughter)"
NUMBER_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]
NUMBER_RE = r"(?:\d+|" + "|".join(NUMBER_WORDS) + r")"
SINGULAR_OF = {
    "children": "child",
    "sons": "son",
    "daughters": "daughter",
    "kids": "kid",
}

HEALTH_WORDS = re.compile(
    r"\b(cancer|leukemia|lymphoma|tumou?r|alzheimer'?s|dementia|parkinson'?s|stroke|heart\s+attack|heart\s+failure|"
    r"cardiac|covid(?:-19)?|coronavirus|pneumonia|als|lou\s+gehrig'?s|diabetes|kidney\s+failure|dialysis|"
    r"overdose|suicide|addiction|illness|disease|sickness|long\s+battle|battle\s+with|chemotherapy|hospice\s+care|"
    r"multiple\s+sclerosis|copd|sepsis|depression)\b",
    re.IGNORECASE,
)
FAITH_WORDS = re.compile(
    r"\b(church|parish|congregation|synagogue|temple|mosque|ministry|ministries|pastor|deacon|deaconess|elder|"
    r"priest|rabbi|imam|baptist|catholic|methodist|lutheran|presbyterian|episcopal|pentecostal|evangelical|mormon|"
    r"latter-day|jewish|muslim|islamic|hindu|buddhist|sikh|faith|bible|parishioner)\b",
    re.IGNORECASE,
)
VENUE_SENTENCE = re.compile(
    r"\b(service|services|visitation|viewing|funeral|memorial|mass|burial|interment|inurnment|entombment|"
    r"celebration\s+of\s+life|graveside|wake|repast|reception)\b",
    re.IGNORECASE,
)
VENUE_BEFORE = re.compile(
    r"\b(church|chapel|cathedral|funeral\s+home|mortuary|cemetery|hall|center|centre|temple|synagogue|mosque)\b"
    r"[^.;]{0,40}$",
    re.IGNORECASE,
)

STREET_TYPES = (
    r"(?i:street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|highway|hwy|place|pl|circle|cir|"
    r"parkway|pkwy|terrace|ter|trail|trl|pike|run)"
)
ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?(?:[A-Z][a-z]+\s+){1,3}" + STREET_TYPES + r"\b\.?"
    r"(?:\s*,?\s*(?:apt|apartment|unit|suite|#)\.?\s*\w+)?",
)
STREET_ONLY_RE = re.compile(
    r"\b(?:on|at)\s+(?:[A-Z][a-z]+\s+){1,2}" + STREET_TYPES + r"\b"
)

_CAP = r"[A-Z][a-zA-Z'’]*(?:-[A-Z][a-zA-Z'’]*)*"
# A sentence ends at . ! or ? followed by a space, but not after an initial ("Karen F., is") or a title ("St. Jude").
_SENTENCE_END = re.compile(
    r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\bSt\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bJr\.)(?<!\bSr\.)\s+"
)


def _sentences(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence."""
    spans, start = [], 0
    for m in _SENTENCE_END.finditer(text):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(text)))
    return spans


# --------------------------------------------------------------------------------------------------------------------
# Deceased
# --------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Deceased:
    words: frozenset[str]
    first: str
    last: str
    suffix: str


def _deceased(name: str) -> _Deceased:
    words = [w.strip(".,\"'()“”‘’").lower() for w in name.split()]
    words = [w for w in words if w]
    suffix = words[-1].rstrip(".") if words and words[-1] in SUFFIXES else ""
    core = [w for w in words if w not in SUFFIXES]
    return _Deceased(
        words=frozenset(core),
        first=core[0] if core else "",
        last=core[-1] if core else "",
        suffix=suffix,
    )


# --------------------------------------------------------------------------------------------------------------------
# Grandchildren and minors
# --------------------------------------------------------------------------------------------------------------------

_ITEM = _CAP + r"(?:\s+\([^)]{1,40}\))?(?:\s+" + _CAP + r")*"
_LIST = _ITEM + r"(?:\s*(?:,\s*(?:and\s+|&\s+)?|\s+and\s+|\s*&\s*)" + _ITEM + r")*"
_GRAND_LIST_RE = re.compile(
    r"(?P<num>\b"
    + NUMBER_RE
    + r"\s+)?(?P<rel>\b"
    + GRAND_PLURAL
    + r")(?P<sep>\s*[:,]?\s*)(?P<list>"
    + _LIST
    + r")",
    re.IGNORECASE,
)
_GRAND_ONE_RE = re.compile(
    r"(?P<pre>\b(?:his|her|their|a|one)\s+)?(?P<rel>\b"
    + GRAND_SINGULAR
    + r")(?P<sep>\s*,?\s*)(?P<list>"
    + _ITEM
    + r")",
    re.IGNORECASE,
)
_MINOR_RE = re.compile(
    r"(?P<name>"
    + _CAP
    + r"(?:\s+"
    + _CAP
    + r")*)\s*(?:\(\s*(?:age\s+)?(?P<a1>\d{1,2})\s*\)|,\s*(?:age\s+)?(?P<a2>\d{1,2})\s*,)"
)


def _split_items(lst: str) -> list[str]:
    no_parens = re.sub(r"\([^)]*\)", "", lst)
    parts = re.split(r"\s*,\s*(?:and\s+|&\s+)?|\s+and\s+|\s*&\s*", no_parens)
    return [p for p in parts if p.strip()]


def _number_word(n: int) -> str:
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else str(n)


def _grand_lists(text: str, flags: list[PrivacyFlag]) -> str:
    def plural(m: re.Match[str]) -> str:
        items = _split_items(m.group("list"))
        # Case-insensitive matching let a lower-case word in; a list item must be capitalised.
        if not items or not all(i.strip()[:1].isupper() for i in items):
            return m.group(0)
        rel = m.group("rel")
        num = (m.group("num") or "").strip()
        if not num:
            num = _number_word(len(items))
            if len(items) == 1:
                tail = rel.rsplit("grand", 1)
                rel = tail[0] + "grand" + SINGULAR_OF.get(tail[1].lower(), tail[1])
                num = "a"
        return f"{num} {rel}"

    text = _GRAND_LIST_RE.sub(plural, text)

    def single(m: re.Match[str]) -> str:
        if not m.group("list")[:1].isupper():
            return m.group(0)
        pre = m.group("pre") or ""
        return f"{pre}{m.group('rel')}" if pre else f"a {m.group('rel')}"

    text = _GRAND_ONE_RE.sub(single, text)

    def minor(m: re.Match[str]) -> str:
        age = int(m.group("a1") or m.group("a2"))
        if age >= 18:
            return m.group(0)
        flags.append(PrivacyFlag("minor", f"a child, age {age}"))
        return f"a child (age {age})" if m.group("a1") else f"a child, age {age},"

    return _MINOR_RE.sub(minor, text)


# --------------------------------------------------------------------------------------------------------------------
# Addresses
# --------------------------------------------------------------------------------------------------------------------


def _sentence_at(text: str, pos: int) -> str:
    for a, b in _sentences(text):
        if a <= pos <= b:
            return text[a:b]
    return text


def _is_venue(text: str, start: int) -> bool:
    return bool(
        VENUE_SENTENCE.search(_sentence_at(text, start))
        or VENUE_BEFORE.search(text[max(0, start - 60) : start])
    )


_CONNECTOR_WORDS = frozenset(["at", "on", "of", "from"])


def _connector_len(gap: str) -> int:
    """Length of the comma or connecting word that ends ``gap`` and goes with the address after it.

    Matches what ``(\\s*,\\s*|\\s+(?:at|on|of|from)\\s+)$`` would, by a backward scan rather than a regex, so a long
    run of spaces costs linear time (an end-anchored search is quadratic on it).
    """
    j = len(gap)
    while j > 0 and gap[j - 1].isspace():
        j -= 1
    if j > 0 and gap[j - 1] == ",":
        k = j - 1
        while k > 0 and gap[k - 1].isspace():
            k -= 1
        return len(gap) - k
    if j == len(gap):  # a connecting word needs a space after it
        return 0
    w = j
    while w > 0 and gap[w - 1].isascii() and gap[w - 1].isalpha():
        w -= 1
    if gap[w:j] not in _CONNECTOR_WORDS or w == 0 or not gap[w - 1].isspace():
        return 0
    while w > 0 and gap[w - 1].isspace():
        w -= 1
    return len(gap) - w


def _addresses(text: str, flags: list[PrivacyFlag]) -> str:
    out: list[str] = []
    last = 0
    for m in ADDRESS_RE.finditer(text):
        if _is_venue(text, m.start()):
            continue
        a, b = m.start(), m.end()
        # Take the connecting word or comma with it ("at 412 Elm Street", ", 412 Elm St.,").
        # The comma after it stays: "at her home, 412 Elm Street, surrounded" -> "at her home, surrounded".
        a -= _connector_len(text[last:a])
        out.append(text[last:a])
        last = b
    out.append(text[last:])
    text = "".join(out)
    for m in STREET_ONLY_RE.finditer(text):
        if not _is_venue(text, m.start()):
            flags.append(PrivacyFlag("address", m.group(0)))
    return text


# --------------------------------------------------------------------------------------------------------------------
# Names
# --------------------------------------------------------------------------------------------------------------------

_TOKEN_RE = re.compile(
    r"\"[^\"]{1,20}\"|“[^”]{1,20}”|\([^)]{1,30}\)|[A-Za-z][A-Za-z'’]*(?:-[A-Za-z][A-Za-z'’]*)*\.?|\S"
)


@dataclass
class _Tok:
    text: str
    start: int
    end: int

    @property
    def low(self) -> str:
        return self.text.lower().rstrip(".")

    @property
    def is_cap(self) -> bool:
        return self.text[:1].isupper() and self.text[:1].isalpha()

    @property
    def is_initial(self) -> bool:
        return bool(re.fullmatch(r"[A-Z]\.?", self.text))

    @property
    def is_aside(self) -> bool:
        return self.text[:1] in '"“('


def _surname_initial(words: list[str]) -> str:
    return words[0][:1].upper() + "."


class _Namer:
    def __init__(self, deceased: _Deceased) -> None:
        self.deceased = deceased
        self.given = given_names()

    def _starts_name(self, toks: list[_Tok], i: int, after_relation: bool) -> bool:
        t = toks[i]
        if (
            not t.is_cap
            or t.is_initial
            or t.text.endswith(".")
            and t.low not in self.given
        ):
            return False
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if t.low in AMBIGUOUS_GIVEN:
            # "June 3", "Grant funding": not a name; "June Carter": a name.
            return bool(
                nxt and (nxt.is_cap or nxt.is_aside) and not nxt.text[:1].isdigit()
            )
        return after_relation or t.low in self.given

    def _span(self, toks: list[_Tok], i: int) -> tuple[int, list[int]]:
        """End index (exclusive) and the indexes of the surname words of a name starting at ``i``."""
        j = i + 1
        name_words: list[int] = []
        while j < len(toks):
            t = toks[j]
            if t.is_aside or t.is_initial:
                j += 1
                continue
            if (
                t.low in PARTICLES
                and not t.is_cap
                or (t.low in PARTICLES and t.text.endswith("."))
            ):
                k = j
                while k < len(toks) and toks[k].low in PARTICLES:
                    k += 1
                if k < len(toks) and toks[k].is_cap and k > j:
                    name_words.extend(range(j, k))
                    j = k
                    continue
                break
            if t.is_cap and t.low not in SUFFIXES:
                name_words.append(j)
                j += 1
                # A word that ends the sentence ("Smith.") ends the name too; an initial ("J.") doesn't reach here.
                if t.text.endswith(".") and t.low not in PARTICLES:
                    break
                continue
            break
        # Trailing particles without a capitalised word after them aren't part of the name.
        while name_words and toks[name_words[-1]].low in PARTICLES:
            name_words.pop()
        return j, name_words

    def apply(
        self, text: str, flags: list[PrivacyFlag]
    ) -> tuple[str, list[tuple[int, int]]]:
        toks = [_Tok(m.group(0), m.start(), m.end()) for m in _TOKEN_RE.finditer(text)]
        edits: list[tuple[int, int, str]] = []
        shortened: list[tuple[int, int]] = []
        i = 0
        while i < len(toks):
            prev_text = text[max(0, toks[i].start - 40) : toks[i].start]
            after_relation = bool(
                re.search(
                    RELATION_RE + r"[\s,:]*(?:\b(?:and|&)\s+)?$",
                    prev_text,
                    re.IGNORECASE,
                )
            )
            if not self._starts_name(toks, i, after_relation):
                i += 1
                continue
            end, surname = self._span(toks, i)
            # Keep only the surname group: the last run of particles and capitalised words.
            if not surname:
                i += 1
                continue
            nxt = toks[end] if end < len(toks) else None
            suffix = ""
            if nxt and nxt.low in SUFFIXES:
                suffix = nxt.low
            elif (
                nxt
                and nxt.text == ","
                and end + 1 < len(toks)
                and toks[end + 1].low in SUFFIXES
            ):
                suffix = toks[end + 1].low
            # An organisation or a place ("Hope Lutheran Church", "Grant County", "Johnson Funeral Home").
            if any(toks[k].low in ENTITY_WORDS for k in surname) or (
                nxt and nxt.low in ENTITY_WORDS
            ):
                i = end + 1
                continue
            first = toks[i]
            words = [toks[k].low for k in [i, *surname]]
            if self._is_deceased(words, toks, i, end, suffix):
                i = end
                continue
            if not after_relation and first.low not in self.given:
                i = end
                continue
            # The surname group: from the first particle or capital word of the last run.
            run_start = len(surname) - 1
            while (
                run_start > 0
                and (surname[run_start - 1] == surname[run_start] - 1)
                and (toks[surname[run_start - 1]].low in PARTICLES)
            ):
                run_start -= 1
            last_words = [toks[k].text for k in surname[run_start:]]
            stop = end
            if suffix:
                stop = end + (2 if nxt and nxt.text == "," else 1)
            replacement = f"{first.text} {_surname_initial(last_words)}"
            a, b = first.start, toks[stop - 1].end
            # A suffix written "Jr." keeps the full stop out of the sentence; the initial already ends in one.
            edits.append((a, b, replacement))
            i = stop
        out, last = [], 0
        for a, b, rep in edits:
            out.append(text[last:a])
            shortened.append(
                (sum(len(s) for s in out), sum(len(s) for s in out) + len(rep))
            )
            out.append(rep)
            last = b
        out.append(text[last:])
        return "".join(out), shortened

    def _is_deceased(
        self, words: list[str], toks: list[_Tok], i: int, end: int, suffix: str
    ) -> bool:
        d = self.deceased
        if not d.last or words[-1] != d.last:
            return False
        # "Paul Grady Jr." is the son of "Paul Grady Sr.".
        if suffix != d.suffix:
            return False
        if words[0] == d.first:
            return True
        # A nickname: the deceased's first name is in the span ("Robert "Bob" Smith", "Bob (Robert) Smith").
        inner = " ".join(t.text.lower() for t in toks[i:end])
        return bool(re.search(r"\b" + re.escape(d.first) + r"\b", inner))


def _unsure_survivors(
    text: str,
    shortened: list[tuple[int, int]],
    deceased: _Deceased,
    flags: list[PrivacyFlag],
) -> None:
    """A capitalised pair right after a relationship word that wasn't shortened and isn't the deceased."""
    for m in re.finditer(
        r"(?i:" + RELATION_RE + r")[\s,:]+(?P<name>[A-Z][a-z'’]+\s+[A-Z][a-z'’]+)", text
    ):
        a = m.start("name")
        if any(s <= a < e for s, e in shortened):
            continue
        words = m.group("name").lower().split()
        if words[-1] == deceased.last and words[0] in deceased.words:
            continue
        if words[-1] in ENTITY_WORDS:
            continue
        flags.append(PrivacyFlag("unsure", _excerpt(text, a)))


# --------------------------------------------------------------------------------------------------------------------
# Flags
# --------------------------------------------------------------------------------------------------------------------


def _excerpt(text: str, pos: int, width: int = 160) -> str:
    s = _sentence_at(text, pos).strip()
    return s if len(s) <= width else s[: width - 1].rstrip() + "…"


def _sensitive_flags(
    text: str, shortened: list[tuple[int, int]], flags: list[PrivacyFlag]
) -> None:
    for m in HEALTH_WORDS.finditer(text):
        flags.append(PrivacyFlag("health", _excerpt(text, m.start())))
    for a, b in _sentences(text):
        s = text[a:b]
        if not s.strip() or not FAITH_WORDS.search(s):
            continue
        living = any(a <= x < b for x, _ in shortened) or RELATION_WORDS.search(s)
        if living:
            flags.append(PrivacyFlag("religion", _excerpt(text, a)))


def _dedupe(flags: list[PrivacyFlag]) -> list[PrivacyFlag]:
    seen: set[tuple[str, str]] = set()
    out = []
    for f in flags:
        if (f.kind, f.excerpt) not in seen:
            seen.add((f.kind, f.excerpt))
            out.append(f)
    return out


# --------------------------------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------------------------------


def redact(text: str, deceased_name: str) -> RedactResult:
    """The notice as it may be served, and what a moderator must look at. Pure: no model, network or lookup."""
    flags: list[PrivacyFlag] = []
    deceased = _deceased(deceased_name)
    out = _grand_lists(text, flags)
    out = _addresses(out, flags)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"[ \t]([,.;])", r"\1", out)  # runs are single spaces after the line above
    out, shortened = _Namer(deceased).apply(out, flags)
    _unsure_survivors(out, shortened, deceased, flags)
    _sensitive_flags(out, shortened, flags)
    return RedactResult(out, _dedupe(flags))
