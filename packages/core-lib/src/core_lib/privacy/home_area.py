"""Say where a hidden home is, in words, in place of "(address removed)" (#5560, owner 2026-12-29).

The mask stays the safe first step: ``names.py`` takes the address out, and only then does ``address_in_words`` turn what is
left into a sentence. It never sees the address, so it can't bring one back. Nothing stored changes.

    Demolition ordered at (address removed)
    -> Demolition ordered at a home in Census block group 2, tract 125.02     the area is known
    -> Demolition ordered at a home (address not shown)                       a home, but no one area
    -> Demolition ordered at an address (not shown)                           our records don't say it is a home

The area's name is written once, by the dbt macro ``block_group_name``, and stored in ``event_decision_home``. This module
only puts that text in, so another way to name the area is a change to the macro alone.

The area is left out when the text means several addresses, and when it names a private person ("Jane D."): the area would
then say where that person lives. For quotes and transcripts don't call this: a quote keeps the speaker's own words, and the
bracket shows where we cut it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from core_lib.privacy.names import ADDRESS_MASK, _lift_marks, _rebuild


@dataclass(frozen=True)
class Home:
    """Every address a decision's text gives is a private home. ``area`` is None when we can't say one area for them."""

    area: str | None = None


#: A decision with no row here is not known to be about a home, and its hidden address is called "an address".
HOMES_SQL = "select event_decision_id, area_name from event_decision_home where event_decision_id = any($1::text[])"


def homes_by_decision(rows: Iterable[Any]) -> dict[str, Home]:
    return {r["event_decision_id"]: Home(r["area_name"]) for r in rows}


async def load_homes(conn: Any, decision_ids: Iterable[str]) -> dict[str, Home]:
    """The homes of these decisions, in one read (an asyncpg connection)."""
    ids = sorted(set(decision_ids))
    return homes_by_decision(await conn.fetch(HOMES_SQL, ids)) if ids else {}


_M = re.escape(ADDRESS_MASK)
#: House numbers left in front of a mask ("12 and ", "620-", the "12 1/" of "12 1/2"), when what comes before them shows they
#: belong to the address.
_NUMBERS = r"(?:\d+[A-Za-z]?(?:\s*,\s*\d+[A-Za-z]?)*(?:\s+1/|\s*[-–/]\s*|\s*,?\s*(?:and|or|&)\s*))+"
_LEADS = "".join(rf"|(?<=\b{w} )" for w in ("at", "for", "of", "on", "from", "and", "to", "between", "property", "properties"))
_LEAD_NUMBERS = re.compile(rf"(?:(?:^|(?<=: ){_LEADS})({_NUMBERS})|(?<=\bat )(\d+[A-Za-z]?\s+))$", re.IGNORECASE)
_RUN = re.compile(rf"{_M}(?:\s*(?:,\s*(?:and\b|or\b|&)?|\band\b|\bor\b|&|/|;\s*(?:and\b)?)\s*(?:{_NUMBERS})?{_M})*")
#: What can be left of the address after a mask: a unit, the rest of a street that is a number ("… 7800 South", "Highway 25"),
#: or the street's compass word.
_REST = re.compile(
    r"(?:,?\s*(?:(?i:unit|apt|apartment|suite|ste)\b\.?\s*#?(?:[A-Z]?\d[\w-]*|[A-Z])\b|#\s?\w+))"
    r"|\s+\d{1,5}\s+(?:North|South|East|West|[NSEW])\b(?:\.(?=\s+[a-z(]|,))?"
    r"|\s+\d{1,5}(?=$|\s*[;:()]|[.,](?!\d))"
    r"|\s+(?:North|South|East|West)(?:east|west)?\b(?!\s+(?:Side|End|Park|Street|Avenue|Road|District))"
    r"|\s+(?:NE|NW|SE|SW|[NSEW])\b(?:\.(?=\s+[a-z(]|,))?"
)
_NAMED = re.compile(r"\b[A-Z][a-z'’-]+ [A-Z]\.(?=[\s,;'’)]|$)|\b(?:Mr|Mrs|Ms|Miss|Dr)\.? [A-Z]\.|\[name\]")
_AFTER_NAME = re.compile(r"(?:[A-Z]\.|\[name\]),?(?:\s+(?:of|at|from))?$")

#: Things that stand somewhere by themselves: "the property in <area>", never "the property at a home".
_PLACE = (
    r"(?:homes?|houses?|residences?|dwellings?|propert(?:y|ies)|duplex(?:es)?|townho(?:me|use)s?|apartments?|condominiums?|parcels?|lots?|land"
    r"|sites?|acres?|acreage|tracts?|structures?|buildings?|developments?|redevelopments?|projects?|subdivisions?|complex(?:es)?|facilit(?:y|ies)"
    r"|towers?|business(?:es)?|stores?|restaurants?|daycares?|centers?|parks?|plants?|schools?|church(?:es)?|housing|units?|location|area|district"
    r"|expansion|yard|garden|hotels?|stations?|warehouses?|space)"
)
_THING_AT = re.compile(rf"\b({_PLACE})((?:,?\s+(?:is|are|was|were))?,?\s+(?:located|situated))?\s+(?:at|on|in)(?:\s+(?:approximately|about))?$", re.IGNORECASE)
_LOCATED_AT = re.compile(r"\b(located|situated)\s+(?:at|on|in)(?:\s+(?:approximately|about))?$", re.IGNORECASE)
_ARTICLE = re.compile(r"(?:^|(?<=\s))(the|this|that|its|their|his|her|a|an|said)$", re.IGNORECASE)
#: A hidden address can follow these as "a home …"; after any other word it is an aside, "(address not shown)".
_TAKES_A_HOME = re.compile(
    r"(?:^|[.,:;!?—–|\"“/&-]|\b(?:at|for|of|on|in|from|to|near|by|with|and|or|along|between|behind|beside|regarding|concerning|over|about|against"
    r"|into|as|than|is|was|were|are|but|that|when|if|because|including|through|via|versus|vs|approximately|re-?zon(?:e|es|ed|ing)|acquir(?:e|es|ed|ing)"
    r"|purchas(?:e|es|ed|ing)|bu(?:y|ys|ying)|s(?:ell|ells|old|elling)|declar(?:e|es|ed|ing)|approv(?:e|es|ed|ing)|den(?:y|ies|ied|ying)|remov(?:e|es|ed|ing)"
    r"|demolish(?:es|ed|ing)?|annex(?:es|ed|ing)?|continu(?:e|es|ed|ing)|tabl(?:e|es|ed|ing)|allow(?:s|ed|ing)?|require(?:s|d)?|find(?:s|ing)?|found"
    r"|add(?:s|ed|ing)?|abat(?:e|es|ed|ing)|inspect(?:s|ed|ing)?|designat(?:e|es|ed|ing)|vacat(?:e|es|ed|ing)|condemn(?:s|ed|ing)?|leas(?:e|es|ed|ing)"
    r"|subdivid(?:e|es|ed|ing)|convert(?:s|ed|ing)?|order(?:s|ed|ing)?|repair(?:s|ed|ing)?|secur(?:e|es|ed|ing)|clear(?:s|ed|ing)?|discuss(?:es|ed|ing)?))$",
    re.IGNORECASE,
)
#: A mask in front of its noun: "the (address removed) rezoning request". The words up to the last of these nouns go first.
_NOUN = re.compile(
    rf"{_PLACE}|alterations?|variances?|use|permits?|plans?|contracts?|conditions|demolition|applications?|storage|modifications?|acquisition|wells?"
    r"|rezoning|zoning|litigation|lawsuit|settlement|case|additions?|proposals?|hearings?|signs?|signage|requests?|improvements?|patio|parking|garages?"
    r"|drainage|repairs?|sewer|water|construction|setbacks?|appeals?|liens?|easements?|annexation|vacation|renovations?|remodel|extensions?|amendments?"
    r"|sale|lease|purchase|orders?|reviews?|fences?|sheds?|decks?|pools?|porch|driveways?|licenses?|rentals?|systems?|replacement|removal|closure"
    r"|violations?|nuisance|agreements?|changes?|owners?|tenants?|residents?|support|item|matter|abatement|consolidation|split|plat|exception|waiver",
    re.IGNORECASE,
)
_WORD = re.compile(r"\s+([A-Za-z][A-Za-z'’-]*)")
_ABOUT = re.compile(r"litigation|lawsuit|settlement|case|contracts?|agreements?|matter|item", re.IGNORECASE)
#: Words that end the noun's own words: what follows is the rest of the sentence.
_ENDS_NOUN = frozenset(
    ["a", "after", "an", "and", "approved", "are", "as", "at", "be", "because", "been", "but", "by", "concerning", "continued", "declared", "deferred", "denied", "despite", "due", "during", "failed", "fails", "following", "for", "from", "granted", "had", "has", "have", "if", "in", "into", "is", "it", "may", "must", "no", "not", "of", "on", "or", "ordered", "over", "passed", "pending", "per", "postponed", "recommended", "regarding", "rejected", "remains", "requires", "since", "subject", "tabled", "than", "that", "the", "to", "under", "until", "up", "upheld", "was", "were", "when", "which", "while", "will", "with", "withdrawn", "within", "without", "would", "approves", "denies", "tables", "declares", "receives", "received", "gets"]
)
_ABBREVIATED = re.compile(r"(?:\b(?:st|no|dr|mr|mrs|ms|jr|sr|vs?|co|inc|ave|rd|blvd|lt|gen|approx|sec|art)|\b[A-Z]|\d)\.$", re.IGNORECASE)


def address_in_words(text: str, home: Home | None = None) -> str:
    """``text`` with each "(address removed)" said as part of its sentence. Text without a mask comes back as it is."""
    if ADDRESS_MASK not in text:
        return text
    plain, marked = _lift_marks(text)
    runs = list(_RUN.finditer(plain))
    one = len(runs) == 1 and runs[0].group().count(ADDRESS_MASK) == 1 and not _NAMED.search(plain)
    edits = []
    for m in runs:
        start, end, said = _edit(plain, m.start(), m.end(), home, one)
        while said[:1] == " " == plain[start : start + 1]:  # the space stays outside a highlight
            start, said = start + 1, said[1:]
        edits.append((start, end, said))
    return _rebuild(plain, marked, edits)


def _edit(plain: str, start: int, end: int, home: Home | None, one: bool) -> tuple[int, int, str]:
    several = plain.count(ADDRESS_MASK, start, end) > 1
    if m := _LEAD_NUMBERS.search(plain[:start]):
        several = several or bool(re.search(r"and|or|&|,", m[0], re.IGNORECASE))
        start = m.start()
    while m := _REST.match(plain, end):
        end = m.end()
        if m[0].startswith(",") and plain[end : end + 1] == ",":  # ", Unit 4B," takes both of its commas
            end += 1
    # "Resolution 26-", "Route 9/": the number is another thing's, and only its dash goes
    before = re.sub(r"(?<=\d)\s*[-–/]$", "", plain[:start].rstrip())
    start = len(before)
    space = " " if before and before[-1] not in "(/-–\"“" else ""

    area = home.area if home and one and not several else None
    aside = "(addresses not shown)" if several else "(address not shown)"
    if area:
        words, where = f"a home in {area}", f"in {area}"
    else:
        what = ("homes" if several else "a home") if home else ("addresses" if several else "an address")
        words, where = f"{what} {aside if home else '(not shown)'}", aside

    if _AFTER_NAME.search(before) and _NAMED.search(before[-40:]):
        return _cut(before, r"(?:,|,?\s+(?:of|at|from))$"), end, " " + ("(address not shown)" if not several else aside)
    if before.endswith("("):
        return start, end, words if area else aside.strip("()")

    article = _ARTICLE.search(before)
    noun = _noun_after(plain[end:])
    head = noun.split()[-1] if noun else ""
    # "at (address removed) Appeal Denied": after "at" only a place can be the noun, "at the (address removed) site"
    if noun and (article or re.fullmatch(_PLACE, head, re.IGNORECASE) or not re.search(r"\bat$", before, re.IGNORECASE)):
        if re.fullmatch(_PLACE, head, re.IGNORECASE):
            tail = where
        else:
            tail = f"{'about' if _ABOUT.fullmatch(head) else 'at'} {words}"
        said = f"{noun.strip()} {tail}"
        if article:
            start, said = article.start(), f"{_article_for(article[1], noun)} {said}"
        elif re.search(r"\b(?:at|on|near)$", before, re.IGNORECASE):
            said = f" the {said}"
        else:
            said = space + said
        return start, end + len(noun), _begin(plain[:start], said)
    if article:
        following = re.match(r"\s+([A-Za-z][\w-]*)", plain[end:])
        if following and following[1].lower() not in _ENDS_NOUN:  # a noun we don't list: it reads well without the address
            return article.start(), end, _article_for(article[1], following[1])
        before = before[: article.start()].rstrip()
        start, space = len(before), " " if before else ""

    if m := _THING_AT.search(before):
        return m.end(2) if m[2] and area else m.end(1), end, f" {where}"
    if m := _LOCATED_AT.search(before):
        return m.end(1), end, f" {where}" if area else f" at {'addresses' if several else 'an address'} (not shown)"
    if m := re.search(r"\s+(?:approximately|about)$", before):
        start = m.start()
        before = before[:start]
    if not _TAKES_A_HOME.search(before):
        return start, end, f"{space}{aside}"
    return start, end, _begin(before, space + words)


def _noun_after(rest: str) -> str | None:
    """The words after a mask that it describes: " rezoning request" in "(address removed) rezoning request denied". Up to
    three other words may come first ("affordable housing", "outdoor storage yard"), then nouns only."""
    found, pos = None, 0
    for k in range(6):
        m = _WORD.match(rest, pos)
        if not m or m[1].lower() in _ENDS_NOUN:
            break
        pos = m.end()
        if _NOUN.fullmatch(m[1]):
            found = pos
        elif found or k > 2:
            break
    return rest[:found] if found else None


def _article_for(article: str, word: str) -> str:
    """The same article, with "a" or "an" as the next word needs it."""
    if article.lower() not in ("a", "an"):
        return article
    word = word.strip().lower()
    new = "an" if word[:1] in "aeiou" and not word.startswith(("use", "uni")) else "a"
    return new.capitalize() if article[0].isupper() else new


def _cut(text: str, pattern: str) -> int:
    m = re.search(pattern, text, re.IGNORECASE)
    return m.start() if m else len(text)


def _begin(before: str, said: str) -> str:
    """``said`` with a capital when it opens the text or a sentence."""
    before = before.rstrip()
    opens = not before or (before[-1] in ".!?" and not _ABBREVIATED.search(before))
    if not opens:
        return said
    k = len(said) - len(said.lstrip())
    return said[:k] + said[k : k + 1].upper() + said[k + 1 :]

