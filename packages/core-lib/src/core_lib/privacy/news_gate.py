"""The headline gate for news stories (#1834): the Python side of the dbt macro ``news_gate``.

``news_story`` (dbt) keeps a headline only when none of these rules fires; ``GET /api/news`` runs the same rules again as a
second layer, with the place's own officials. The word lists are copies of the dbt seeds ``news_withhold_terms``,
``news_given_name_ordinary_words`` and ``news_non_person_names`` (a test in ``tests/test_api_news.py`` fails when they drift); the given names are
``core_lib.privacy.given_names``, the list ``news_given_names`` was exported from. Conservative: it errs toward withholding.
A bare surname with no other cue can pass.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from urllib.parse import urlsplit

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
# Business and building names, and holidays (#5928), that hold a given name (seed news_non_person_names, #5295). A short
# reviewed list of exact phrases, lower-case letters and spaces; a space also matches an apostrophe ("New Year's Eve"). Only the words inside a matched phrase are excused: the same word elsewhere in
# the headline ("Rural King manager John King") still counts as a name.
NON_PERSON_PHRASES: frozenset[str] = frozenset(
    ["benjamin barnes ymca", "christmas eve", "new year s eve", "new years eve", "rural king"]
)

# Websites whose stories are never served as news (#5603), host -> publisher name (seed news_excluded_source, which says why
# for each). Two kinds only: hate sites (AGENTS.md, "Content safety"), and the outlets of groups that argue for one side of a
# question we cover, both sides alike (AGENTS.md, "Nonprofit and neutral"). A newspaper is never here for its opinions.
EXCLUDED_SOURCES: dict[str, str] = {
    "amren.com": "American Renaissance",
    "counter-currents.com": "Counter-Currents",
    "dailystormer.com": "The Daily Stormer",
    "dailystormer.in": "The Daily Stormer",
    "dailystormer.name": "The Daily Stormer",
    "ihr.org": "Institute for Historical Review",
    "nationalvanguard.org": "National Vanguard",
    "patriotfront.us": "Patriot Front",
    "stormfront.org": "Stormfront",
    "theoccidentalobserver.net": "The Occidental Observer",
    "vdare.com": "VDARE",
    "americanfluoridationsociety.org": "American Fluoridation Society",
    "fluoridealert.org": "Fluoride Action Network",
    "ilikemyteeth.org": "Campaign for Dental Health",
    "childrenshealthdefense.org": "Children's Health Defense",
    "ammoland.com": "AmmoLand Shooting Sports News",
    "americas1stfreedom.org": "America's 1st Freedom",
    "bearingarms.com": "Bearing Arms",
    "gunowners.org": "Gun Owners of America",
    "nraila.org": "NRA-ILA",
    "bradyunited.org": "Brady United",
    "everytown.org": "Everytown for Gun Safety",
    "everytownresearch.org": "Everytown Research & Policy",
    "giffords.org": "Giffords",
    "momsdemandaction.org": "Moms Demand Action",
}

_NON_PERSON_RE = re.compile(r"\b(" + "|".join(sorted(NON_PERSON_PHRASES)).replace(" ", "[ '’]") + r")\b")
_TERM_RE = re.compile(r"\b(" + "|".join(sorted(WITHHOLD_TERMS)) + r")\b", re.IGNORECASE)
_TERM_CS_RE = re.compile(r"\b(" + "|".join(sorted(WITHHOLD_TERMS_CASE_SENSITIVE)) + r")\b")
_INITIAL_RE = re.compile(r"(^|[^A-Za-z.])[A-Z]\.\s")
_WORD_RE = re.compile(r"[a-z]+")
# A place-name suffix (#3211). Rule, same as the dbt macro ``news_gate``: a given-name word directly followed by County,
# Parish or Borough, in a story whose state is known, names a place ("Walker County"), not a person. Chosen over a
# `jurisdictions` name lookup because it needs no query or cache in the API, runs identically in SQL and Python, and
# stays narrow: "John Walker arrested" has no suffix after Walker, so it is still withheld. City names are not excused.
_PLACE_SUFFIX = r"\s+(?:county|parish|borough)\b"
# A city or town name in a place phrase (#3251). Second rule, same as the dbt macro ``news_gate``, both conditions
# required: (1) the given-name word is, alone or joined with its neighbours, a city or town name of the story's state
# (``place_names``, loaded by the caller from public.jurisdictions); (2) that name sits in a place phrase: preceded by
# "city of" or "town of", or directly followed by city, council, commission, mayor, board, police, schools,
# planning, zoning or school board (#5796). "Jackson council approves data center" (MS) passes; "Jackson Smith speaks at council" and
# "Jackson Smith arrested" are withheld, because the name alone would excuse a private person.
_PLACE_BEFORE = ("city of", "town of")
_PLACE_AFTER = ("city", "council", "commission", "mayor", "board", "police", "schools", "planning", "zoning",
                "school board")


def normalize_place_words(text: str) -> str:
    """Lower-case letters only, words joined by one space ("Mount Vernon" -> "mount vernon")."""
    return " ".join(_WORD_RE.findall(text.lower()))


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


def is_place_phrase_word(title: str, word: str, state_code: str | None, place_names: Iterable[str] = ()) -> bool:
    """True when ``word`` is part of a city or town name of the story's state that sits in a place phrase (#3251)."""
    if not (state_code and state_code.strip()):
        return False
    norm = " " + normalize_place_words(title) + " "
    before = "|".join(re.escape(x) for x in _PLACE_BEFORE)
    after = "|".join(_PLACE_AFTER)
    for name in place_names:
        n = normalize_place_words(name)
        if not n or word not in n.split() or f" {n} " not in norm:
            continue
        if re.search(rf" (?:{before}) {re.escape(n)} ", norm) or re.search(rf" {re.escape(n)} (?:{after}) ", norm):
            return True
    return False


def given_name_tokens(title: str, state_code: str | None = None, place_names: Iterable[str] = ()) -> set[str]:
    """Words of the headline (hyphens split, any case) that are given names and not also ordinary words, minus a word
    that is part of a place name of the story's state ("Walker County"; "Jackson council" with Jackson in
    ``place_names``). Words inside a ``NON_PERSON_PHRASES`` match are not read at all."""
    places = list(place_names)
    return {
        w for w in _WORD_RE.findall(_NON_PERSON_RE.sub(" ", title.lower()))
        if w in given_names() and w not in ORDINARY_WORDS and not is_place_name_word(title, w, state_code)
        and not (places and is_place_phrase_word(title, w, state_code, places))
    }


def names_unexplained(
    title: str, official_keys: Iterable[str] = (), public_figures: Iterable[str] = (), state_code: str | None = None,
    place_names: Iterable[str] = (),
) -> bool:
    """True when a given name is in the headline that no official of the place ("first last" keys) and no public figure
    accounts for: the name must start a full official name found in the headline, or be a word of a public figure's name."""
    low = title.lower()
    keys = [k for k in official_keys if k and re.search(r"\b" + re.escape(k.split()[0]) + r"\s+(\w+\s+)?" + re.escape(k.split()[-1]) + r"\b", low)]
    figs = [f for f in public_figures if f and re.search(r"\b" + re.escape(f) + r"\b", low)]
    for w in given_name_tokens(title, state_code, place_names):
        if any(k.split()[0] == w for k in keys):
            continue
        if any(w in f.split() for f in figs):
            continue
        return True
    return False


def headline_withheld(
    title: str, official_keys: Iterable[str] = (), public_figures: Iterable[str] = (), state_code: str | None = None,
    place_names: Iterable[str] = (),
) -> str | None:
    """The first rule that withholds the headline ("term", "name", "initial", "caps"), or None when it may be served."""
    if has_withhold_term(title):
        return "term"
    if has_initial(title):
        return "initial"
    if mostly_capitals(title):
        return "caps"
    if names_unexplained(title, official_keys, public_figures, state_code, place_names):
        return "name"
    return None


def _source_key(name: str) -> str:
    """Letters and digits only, lower-case, a leading "the" and "www." dropped: how two spellings of a publisher compare."""
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"^(?:the\s+|www\.)", "", name.strip().lower()))


_EXCLUDED_NAME_KEYS = frozenset(_source_key(n) for pair in EXCLUDED_SOURCES.items() for n in pair)


def is_excluded_source(url: str | None, publisher: str | None = None) -> bool:
    """True when a story comes from a site in ``EXCLUDED_SOURCES`` or one of its subdomains. A pasted story links to a search
    for its headline, so the publisher's name (or its host, as the GDELT feed writes it) is checked as well."""
    try:
        host = (urlsplit((url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return True  # not a readable address: nothing we can link to
    if any(host == h or host.endswith("." + h) for h in EXCLUDED_SOURCES):
        return True
    return bool(publisher) and _source_key(publisher) in _EXCLUDED_NAME_KEYS
