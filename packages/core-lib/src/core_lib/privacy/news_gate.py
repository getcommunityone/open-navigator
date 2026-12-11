"""The headline gate for news stories (#1834): the Python side of the dbt macro ``news_gate``.

``news_story`` (dbt) keeps a headline only when none of these rules fires; ``GET /api/news`` runs the same rules again as a
second layer, with the place's own officials. The word lists are copies of the dbt seeds ``news_withhold_terms`` and
``news_given_name_ordinary_words`` (a test in ``tests/test_api_news.py`` fails when they drift); the given names are
``core_lib.privacy.given_names``, the list ``news_given_names`` was exported from. Conservative: it errs toward withholding.
A bare surname with no other cue can pass.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from core_lib.privacy.given_names import given_names
from core_lib.privacy.names import _default_public_figures

# Words that mark a story about one person or incident (seed news_withhold_terms, case-insensitive rows).
WITHHOLD_TERMS: frozenset[str] = frozenset(
    ["arrested", "arrest", "arrests", "charged", "charges", "charging", "sues", "sued", "suing", "lawsuit", "detained", "detention", "deported", "deportation", "killed", "kills", "dies", "died", "death", "dead", "obituary", "shot", "shooting", "shootings", "stabbing", "stabbed", "suspect", "suspects", "accused", "indicted", "indictment", "sentenced", "convicted", "conviction", "guilty", "teen", "teens", "teenager", "teenagers", "student", "students", "child", "children", "kid", "kids", "boy", "boys", "girl", "girls", "woman", "women", "man", "men", "mother", "father", "son", "daughter", "wife", "husband", "resident", "victim", "victims", "family", "families", "widow", "cancer", "autistic", "autism", "disabled", "pregnant", "transgender", "gay", "lesbian", "muslim", "jewish", "christian", "catholic", "undocumented", "immigrant", "immigrants", "murder", "murdered", "homicide", "assault", "assaulted", "rape", "raped", "abuse", "abused"]
)
# Case-sensitive rows of the same seed ("ICE" is the agency; "ice" is not).
WITHHOLD_TERMS_CASE_SENSITIVE: frozenset[str] = frozenset(['ICE'])
# Given names that are also ordinary words; they do not count as a name on their own (seed news_given_name_ordinary_words).
ORDINARY_WORDS: frozenset[str] = frozenset(
    ["art", "bill", "camera", "case", "chase", "chip", "court", "day", "development", "family", "grant", "homeowners", "hope", "housing", "investment", "laws", "long", "major", "may", "miles", "owner", "partnership", "power", "price", "red", "said", "sue", "summer", "supreme", "will", "worth"]
)

_TERM_RE = re.compile(r"\b(" + "|".join(sorted(WITHHOLD_TERMS)) + r")\b", re.IGNORECASE)
_TERM_CS_RE = re.compile(r"\b(" + "|".join(sorted(WITHHOLD_TERMS_CASE_SENSITIVE)) + r")\b")
_INITIAL_RE = re.compile(r"(^|[^A-Za-z.])[A-Z]\.\s")
_WORD_RE = re.compile(r"[a-z]+")
# A place-name suffix (#3211). Rule, same as the dbt macro ``news_gate``: a given-name word directly followed by County,
# Parish or Borough, in a story whose state is known, names a place ("Walker County"), not a person. Chosen over a
# `jurisdictions` name lookup because it needs no query or cache in the API, runs identically in SQL and Python, and
# stays narrow: "John Walker arrested" has no suffix after Walker, so it is still withheld. City names are not excused.
_PLACE_SUFFIX = r"\s+(?:county|parish|borough)\b"


def public_figures() -> frozenset[str]:
    """The reviewed public-figure allow-list (the trending_term_public_figure seed), lower-case."""
    return _default_public_figures()


def has_withhold_term(title: str) -> bool:
    return bool(_TERM_RE.search(title) or _TERM_CS_RE.search(title))


def has_initial(title: str) -> bool:
    """An initial before a space ("J. Smith", "John A. Smith"); "U.S." and "D.C." are not."""
    return bool(_INITIAL_RE.search(title))


def mostly_capitals(title: str) -> bool:
    letters = [c for c in title if c.isascii() and c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) > 0.5


def is_place_name_word(title: str, word: str, state_code: str | None) -> bool:
    """True when ``word`` is directly followed by County, Parish or Borough and the story's state is known (#3211)."""
    return bool(state_code and state_code.strip() and re.search(r"\b" + re.escape(word) + _PLACE_SUFFIX, title.lower()))


def given_name_tokens(title: str, state_code: str | None = None) -> set[str]:
    """Words of the headline (hyphens split, any case) that are given names and not also ordinary words, minus a word
    that is part of a place name of the story's state ("Walker County")."""
    return {
        w for w in _WORD_RE.findall(title.lower())
        if w in given_names() and w not in ORDINARY_WORDS and not is_place_name_word(title, w, state_code)
    }


def names_unexplained(
    title: str, official_keys: Iterable[str] = (), public_figures: Iterable[str] = (), state_code: str | None = None
) -> bool:
    """True when a given name is in the headline that no official of the place ("first last" keys) and no public figure
    accounts for: the name must start a full official name found in the headline, or be a word of a public figure's name."""
    low = title.lower()
    keys = [k for k in official_keys if k and re.search(r"\b" + re.escape(k.split()[0]) + r"\s+(\w+\s+)?" + re.escape(k.split()[-1]) + r"\b", low)]
    figs = [f for f in public_figures if f and re.search(r"\b" + re.escape(f) + r"\b", low)]
    for w in given_name_tokens(title, state_code):
        if any(k.split()[0] == w for k in keys):
            continue
        if any(w in f.split() for f in figs):
            continue
        return True
    return False


def headline_withheld(
    title: str, official_keys: Iterable[str] = (), public_figures: Iterable[str] = (), state_code: str | None = None
) -> str | None:
    """The first rule that withholds the headline ("term", "name", "initial", "caps"), or None when it may be served."""
    if has_withhold_term(title):
        return "term"
    if has_initial(title):
        return "initial"
    if mostly_capitals(title):
        return "caps"
    if names_unexplained(title, official_keys, public_figures, state_code):
        return "name"
    return None
