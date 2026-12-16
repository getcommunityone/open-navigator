"""The known-answer test for a ballot-measure location (#2110). Pure functions; no I/O.

A past measure (from NCSL statewide results or our meeting extractions) is a test case. A candidate page passes the
case when its text names the measure for the right election year:

* the measure's letter or number ("Amendment 1", "Question 3", "Proposition 118", "Measure A") appears with its
  type word, or
* at least ``TITLE_SHARE`` of the title's significant words appear inside one window of the page text,

and the election year appears on the page (or in its URL). The matched passage is kept as evidence.

``score`` gives recall (cases matched on the chosen page) and precision (candidate pages that list any measure), and
``passes_bar`` applies the bar fixed before results are seen: statewide recall of at least 90%. Below the bar the
location is "not found", never guessed.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

TITLE_SHARE = 0.8
WINDOW_WORDS = 60
PASSAGE_CHARS = 240
STATEWIDE_BAR = 0.90
MIN_TITLE_WORDS = 3

MEASURE_TYPES = (
    "amendment",
    "constitutional amendment",
    "question",
    "proposition",
    "prop",
    "measure",
    "issue",
    "initiative",
    "referendum",
    "referred question",
    "ballot question",
    "proposal",
)
_TYPE_RE = "|".join(re.escape(t) for t in sorted(MEASURE_TYPES, key=len, reverse=True))
_LABEL_RE = re.compile(
    rf"\b(?P<type>{_TYPE_RE})\s*(?:no\.?|number|#)?\s*(?P<label>[a-z]{{1,2}}|\d{{1,4}}[a-z]?)\b",
    re.IGNORECASE,
)

STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "to",
        "and",
        "or",
        "for",
        "in",
        "on",
        "at",
        "by",
        "with",
        "from",
        "as",
        "is",
        "be",
        "shall",
        "should",
        "would",
        "that",
        "this",
        "which",
        "its",
        "it",
        "into",
        "upon",
        "any",
        "all",
        "no",
        "not",
        "amend",
        "amending",
        "amendment",
        "constitution",
        "constitutional",
        "state",
        "county",
        "city",
        "act",
        "measure",
        "proposition",
        "question",
        "issue",
        "relating",
        "concerning",
    ]
)


@dataclass(frozen=True)
class MeasureCase:
    key: str
    title: str
    year: int
    label: str | None = None  # "Amendment 1", "Measure A"


@dataclass(frozen=True)
class Match:
    key: str
    url: str
    matched: bool
    passage: str | None
    how: str | None  # label | title


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (text or "").lower())


def significant_words(title: str) -> list[str]:
    seen: list[str] = []
    for w in _words(title):
        w = w.strip("'")
        if len(w) > 2 and w not in STOP and w not in seen:
            seen.append(w)
    return seen


def _label_key(text: str) -> tuple[str, str] | None:
    m = _LABEL_RE.search(text or "")
    if not m:
        return None
    t = m.group("type").lower()
    t = {
        "prop": "proposition",
        "constitutional amendment": "amendment",
        "ballot question": "question",
    }.get(t, t)
    return t, m.group("label").lower()


def _passage(text: str, start: int, end: int) -> str:
    pad = max(0, (PASSAGE_CHARS - (end - start)) // 2)
    s, e = max(0, start - pad), min(len(text), end + pad)
    return re.sub(r"\s+", " ", text[s:e]).strip()


def match_case(case: MeasureCase, page_text: str, url: str = "") -> Match:
    """Does the page name this measure for its election year? Evidence passage when it does."""
    text = page_text or ""
    if str(case.year) not in text and str(case.year) not in url:
        return Match(case.key, url, False, None, None)

    want = _label_key(case.label or "")
    if want is not None:
        for m in _LABEL_RE.finditer(text):
            got = _label_key(m.group(0))
            if got == want:
                return Match(
                    case.key, url, True, _passage(text, m.start(), m.end()), "label"
                )

    sig = significant_words(case.title)
    if len(sig) >= MIN_TITLE_WORDS:
        tokens = list(re.finditer(r"[a-z0-9']+", text.lower()))
        need = max(MIN_TITLE_WORDS, math.ceil(TITLE_SHARE * len(sig) - 1e-9))
        sig_set = set(sig)
        for i in range(len(tokens)):
            window = tokens[i : i + WINDOW_WORDS]
            if window[0].group(0).strip("'") not in sig_set:
                continue
            hit = {t.group(0).strip("'") for t in window} & sig_set
            if len(hit) >= need:
                return Match(
                    case.key,
                    url,
                    True,
                    _passage(text, window[0].start(), window[-1].end()),
                    "title",
                )
    return Match(case.key, url, False, None, None)


@dataclass(frozen=True)
class Score:
    cases: int
    matched: int
    recall: float
    pages: int
    pages_listing_any: int
    precision: float


def score(
    cases: Sequence[MeasureCase], pages: Iterable[tuple[str, str]], chosen_url: str
) -> tuple[Score, list[Match]]:
    """Recall of ``cases`` on ``chosen_url``'s page; precision over every candidate page (url, text)."""
    pages = list(pages)
    by_url = dict(pages)
    chosen_text = by_url.get(chosen_url, "")
    matches = [match_case(c, chosen_text, chosen_url) for c in cases]
    listing = sum(
        1
        for url, text in pages
        if _label_key(text) is not None
        or any(match_case(c, text, url).matched for c in cases)
    )
    n_match = sum(m.matched for m in matches)
    return (
        Score(
            cases=len(cases),
            matched=n_match,
            recall=(n_match / len(cases)) if cases else 0.0,
            pages=len(pages),
            pages_listing_any=listing,
            precision=(listing / len(pages)) if pages else 0.0,
        ),
        matches,
    )


def passes_bar(s: Score, bar: float = STATEWIDE_BAR) -> bool:
    """True only with at least one case and recall at or above the bar; otherwise the location is "not found"."""
    return s.cases > 0 and s.recall >= bar
