"""Review page for Pass 2 results (#3042): every meeting's summary, votes and quoted sides, each linked to its moment.

Reads the latest ``pass2-*-report.json`` per meeting under ``data/cache/gemini_audio/<video_id>/`` and the meeting
list(s) the batch ran from, and writes one self-contained HTML page. Each vote and quote links to the YouTube video at
its second. Topic chips use the names in ``dbt_project/seeds/curated_topics.csv``.

What the page does for privacy (AGENTS.md "Privacy and data ethics"): it shows no speaker label or name field; it drops
sides from flagged speakers (possible minor, student, individual case); it strips phone numbers (10 or 7 digits),
emails and street addresses from quotes, the summary and the missed-items list; and in quotes from speakers who are
not officials or staff it cuts a self-introduced full name ("my name is Jane Doe", "I'm Jane Doe", "Good evening,
Jane Doe from ...", "Jane Doe, 123 ...", "Jane Doe here", "Jane Doe speaking"), a full name that opens the quote
("Jane Doe, I'm against this."), a name the speaker gives someone else
("my neighbor Jane Doe"; a child's is removed whole), a spelled-out name, and the turn's own heard name to "First L."
(:func:`shorten_names` lists the patterns; a pattern rule can miss an unusual introduction). Officials' and staff's
names in their own quotes are kept (public role). The summary and agenda titles are shown as the model wrote them; it is told to name no member of the
public there, and nothing here checks that.

    python -m llm.gemini.pass2_review --meetings data/cache/gemini_audio/al2026-pilot-meetings.json \
        --out data/cache/gemini_audio/review/index.html
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from loguru import logger

#: Roles whose names may be shown (public role); every other role's quotes get names cut to "First L.".
PUBLIC_ROLES = ("official", "staff")

_PHONE = re.compile(r"\b(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_STREET_TYPES = (
    "Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Way|Boulevard|Blvd|Circle|Cir|Place|Pl|Parkway|Pkwy|"
    "Trail|Trl|Terrace|Ter|Loop|Cove|Cv|Highway|Hwy|Pike|Run|Path|Square|Sq|Point|Pt|Ridge|Bend|Crossing"
)
_ADDRESS = re.compile(
    r"\b\d{1,6}\s+(?:"
    # a numbered route: "1234 Highway 69 South", "1234 County Road 45"
    r"(?:Highway|Hwy|County\s+Road|County\s+Rd|CR|State\s+Route|Route|US|U\.S\.)\s+\d+[A-Z]?"
    r"(?:\s+(?:North|South|East|West|N|S|E|W)\b)?"
    # a named street: "12 Oak Hill Circle", "1234 Elm Street"
    rf"|(?:[A-Z][\w'-]*\s+){{1,3}}(?:{_STREET_TYPES})\b(?:\s+(?:North|South|East|West|NE|NW|SE|SW|N|S|E|W)\b)?"
    r")"
)


# A 7-digit local number ("555-1234"); one whose last four digits read as a year ("Resolution 123-2024") is left.
_PHONE7 = re.compile(r"\b\d{3}[.-]\d{4}\b(?<![.-](?:19|20)\d\d)")
# A house number and a capitalised street name with no street type, after "live at / live on": "I live at 1234 Elm".
_LIVE_AT = re.compile(
    r"(?P<lead>\b(?i:live[sd]?|living|reside[sd]?)\s+(?i:at|on)\s+)\d{1,6}\s+[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*){0,2}"
)
#: A number after one of these words counts things or names a section, not a house: "last year 300 Main Street
#: businesses closed", "Section 12 Main Street plan".
_NOT_HOUSE_NUMBER_AFTER = {
    "year", "years", "section", "sec", "item", "items", "ordinance", "resolution", "chapter", "article", "no",
    "number", "page", "pages", "rule", "case", "bill", "exhibit", "about", "over", "than", "nearly", "almost",
    "approximately", "some", "those", "these", "all",
}  # fmt: skip


def _address(m: re.Match[str]) -> str:
    before = re.findall(r"[A-Za-z]+", m.string[max(0, m.start() - 20) : m.start()])
    if before and before[-1].lower() in _NOT_HOUSE_NUMBER_AFTER:
        return m.group(0)
    return "[address removed]"


def scrub(text: str) -> str:
    """Remove phone numbers (10 or 7 digits), emails and street addresses from served text (G10)."""
    text = _PHONE.sub("[phone removed]", text or "")
    text = _PHONE7.sub("[phone removed]", text)
    text = _EMAIL.sub("[email removed]", text)
    text = _ADDRESS.sub(_address, text)
    return _LIVE_AT.sub(lambda m: m.group("lead") + "[address removed]", text)


# A name word: any letters, with an apostrophe or hyphen inside ("O'Brien", "Smith-Jones"), so "LaShonda", "DeLuca"
# and "Núñez" are words too. Case is checked in code (``_is_cap``), not in the pattern, because Python's ``re`` has
# no Unicode upper-case class.
_TOKEN = r"[^\W\d_](?:[^\W\d_]|['’-](?=[^\W\d_]))*"
_INITIAL = r"[A-Z]\."
_TITLE = r"(?i:dr|doctor|mr|mrs|ms|miss|pastor|rev|reverend|elder|minister|bishop)\.?"
#: "my name is" and the like say a name follows, so a lower-case pair after them is a name too ("my name is jane doe").
_STRONG_INTRO = r"my\s+name\s+is|my\s+name['’]s|name['’]s|name\s+is"
_INTRO = re.compile(
    rf"\b(?P<intro>(?i:(?P<strong>{_STRONG_INTRO})|i\s+am|i['’]m|this\s+is|(?:i\s+)?go\s+by|call\s+me))\s+"
    rf"(?P<title>{_TITLE}\s+)?"
    rf"(?:(?P<rep>{_TOKEN}),\s+(?=(?P=rep)\b))?"  # "I'm Jane, Jane Doe"
    rf"(?P<name>{_TOKEN}(?:\s+(?:{_INITIAL}|{_TOKEN})){{0,3}})"
)
# A full name before an address, phone or email (scrubbed or not), "here", "speaking", "is my name" or "resident of",
# anywhere in the quote: "Good evening, Jane Doe, 1234 Elm Street", "Jane Doe. 1234 Elm Street", "Jane Doe of 12 Elm
# Street", "Jane Doe here, from Cottondale", "Hi, Jane Doe speaking", "Jane Doe is my name". Words after the first
# may not be "of" or "at", so the name ends before them.
_NAME = rf"{_TOKEN}(?:\s+(?:{_INITIAL}|(?!(?:of|at)\b){_TOKEN})){{1,3}}"
_NAME_BEFORE = re.compile(
    rf"(?P<name>{_NAME})"
    r"(?P<tail>(?:[,.;]|\s+(?:of|at|-|–|—))?\s*(?:\d|\[(?:address|phone|email) removed\])"
    r"|\s+here\b"
    r"|\s+speaking\b"
    r"|\s+is\s+my\s+name\b"
    r"|,\s*(?:a\s+|and\s+(?:I\s+am\s+a\s+)?)?(?i:resident)\s+of\b"
    r"|,\s*(?:and\s+)?I\s+live\b)"
)
# A greeting, a word to the chair, or a "Name:" label, then a full name that ends at a comma, a full stop or
# "from <Place>": "Good evening, Jane Doe from Cottondale", "Mr. Chairman, Jane Doe, I oppose this", "Good evening.
# Jane Doe. I oppose", "Hi everybody, Jane Doe, I've lived here 30 years", "Name: Jane Doe."
_OPENING = (
    r"(?i:good\s+(?:evening|morning|afternoon|day)|hi|hello|hey|greetings|howdy|thank\s+you|thanks)"
    r"(?:\s+(?i:everybody|everyone|all|y['’]all|folks|council|commissioners|members|again|there))?"
    r"|(?i:(?:mr|madam|madame|mister)\.?\s+(?:chairman|chair|chairwoman|mayor|president|speaker))"
    r"|(?i:mayor|chairman|chairwoman|chair|commissioners|council\s+members|council)"
)
_GREETED = re.compile(
    rf"\b(?:(?:{_OPENING})(?:\s*[,.!:;]\s*(?:{_OPENING}))*|(?i:name))(?:\s*[,.!:;-]\s*|\s+)"
    rf"(?P<name>{_NAME})(?=\s*[,.;!?]|\s*$|\s+from\s+[A-Z])"
)
# A full name that opens the quote or a sentence and is followed by "from <Place>": "Jane Doe from District 4."
_FROM_START = re.compile(rf"(?:^|(?<=[.!?]\s))(?P<name>{_NAME})(?=\s+from\s+[A-Z])")
# A full name (first, optional middle name/initial, last) that opens the quote, after a filler word or two ("Yes,",
# "Um,", "Okay.", "Again,", "Sure.", "Yes, ma'am.", "[inaudible]", "...") and an optional title ("Dr."), and ends at
# punctuation (comma, full stop, colon, semicolon, dash), end-of-quote, or a first-person clause opener ("Jane Doe I'm
# against this."), with optional suffix ("Jr.", "Sr.", "II", "III", "IV"). The non-name word lists keep "City Council,"
# "Tuscaloosa County.", "Councilman Jones,", "Pastor Smith," and "Roll Tide," as they are.
_FILLER = (
    r"(?i:yes,?\s+(?:ma['’]?am|sir)|no,?\s+(?:ma['’]?am|sir)|yes|yeah|yep|um+|uh+|okay|ok|so|well|"
    r"alright|all\s+right|again|sure)|\[inaudible\]|…|\.{2,}"
)
_SUFFIX = r"(?:,?\s+(?:Jr\.?|Sr\.?|II|III|IV))"
_OPENS_QUOTE = re.compile(
    rf"^(?P<lead>[\s\"'“‘(\[—–-]*(?:(?:{_FILLER})\s*[,.!:;—–-]?\s+)*(?:{_TITLE}\s+)?)"
    rf"(?P<name>{_TOKEN}(?:\s+(?:{_INITIAL}|{_TOKEN})){{1,2}})"
    rf"(?=(?:{_SUFFIX})?(?:\s*[,.:;—–-](?![\w.])|\s*$"
    rf"|\s+(?:I(?:['’](?:m|ve|ll|d))?\b|we(?:['’](?:re|ve|ll|d))?\b)))"
)
# "my last name is Doe": the surname alone.
_LAST_NAME = re.compile(rf"\b(?P<lead>(?i:my\s+last\s+name\s+is|my\s+surname\s+is|last\s+name['’]s)\s+)(?P<sur>{_TOKEN})")
# Another private person a speaker names: "my neighbor Jane Doe", "my husband John Doe". A child's name goes whole.
_RELATION = re.compile(
    r"\b(?i:my|our)\s+(?P<rel>(?i:neighbou?rs?|husband|wife|friend|partner|fianc[eé]e?|boyfriend|girlfriend|"
    r"mother|father|mom|dad|brother|sister|cousin|aunt|uncle|grandmother|grandfather|co-?worker|colleague|"
    r"son|daughter|child|kid|grandson|granddaughter|grandchild|nephew|niece))\s+"
    rf"(?P<name>{_NAME})"
)
_CHILD = {"son", "daughter", "child", "kid", "grandson", "granddaughter", "grandchild", "nephew", "niece"}
# A name spelled out letter by letter: "J-A-N-E D-O-E".
_SPELLED = re.compile(r"\b[A-Za-z](?:-[A-Za-z]){2,}\b(?:\s+[A-Za-z](?:-[A-Za-z]){1,}\b)*")
#: Capitalised words that end a name rather than belong to it ("I'm Jane And ...", "I am Very Concerned").
_NOT_NAME_WORDS = {
    "i", "and", "or", "but", "the", "a", "an", "of", "in", "on", "at", "to", "for", "from", "with", "by", "here",
    "not", "very", "so", "just", "also", "really", "sure", "concerned", "strong", "strongly", "opposed", "against",
    "glad", "happy", "proud", "grateful", "sorry", "afraid", "asking", "speaking", "calling", "representing",
    "retired", "totally", "completely", "absolutely", "deeply", "truly", "honored", "honoured", "pleased", "worried",
    "tired", "angry", "upset", "thankful", "requesting", "urging", "please", "thank", "thanks", "good", "evening",
    "morning", "afternoon", "hello", "hi", "yes", "no", "okay", "ok", "chairman", "chair", "mayor", "council",
    "councilman", "councilwoman", "councilmember", "pastor", "sister", "brother", "miss", "excuse", "roll",
    "great", "real", "fellow", "item", "section", "god", "los", "mercedes", "jr", "sr", "ii", "iii", "iv",
    "commissioner", "commissioners", "members", "member", "today", "tonight", "now", "again", "still", "only",
    "one", "two", "three", "first", "last", "new", "old", "big", "small", "all", "every", "your", "our", "my",
    "holy", "pro", "public", "catholic", "christmas", "easter", "thanksgiving", "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "sunday", "is", "i'm", "i’m", "i've", "i’ve", "i'll", "i’ll", "i'd", "i’d",
}  # fmt: skip
#: Second words that make a capitalised run a place, body or company, not a person ("this is Tuscaloosa County",
#: "This is Black Warrior River water"). Words that are also common surnames (Park, Hall, Lane, Church, Way) are not
#: listed: a mis-cut place reads oddly, a missed name is a privacy leak.
_NOT_SURNAMES = {
    "County", "City", "Town", "Council", "Commission", "Board", "Department", "Street", "Road", "Avenue", "Drive",
    "Boulevard", "School", "Schools", "District", "Committee", "Center", "Centre", "River", "Creek", "Lake", "Power",
    "Company", "Bank", "Authority", "Association", "Water", "Electric", "Utilities", "University", "College",
    "Hospital", "Patrol", "Police", "Sheriff", "Fire", "Corporation", "Inc", "LLC", "Alabama", "Georgia", "State",
    "States", "America", "Highway", "Parkway", "Baptist", "Methodist", "Club", "Foundation", "Coalition", "Project",
    "Charities", "Comment", "Comments", "Life", "Lives", "Matter", "Matters", "Eve", "Bible", "Ministries", "Ministry",
    "Chapel", "Cathedral", "Hearing", "Meeting", "Night", "Centers", "Services", "Works", "Agency", "Office",
    "Chamber", "Planning", "Zoning", "Housing", "Safety", "Security", "Government", "Administration",
}  # fmt: skip
#: Single words a transcript may put in the name field for a role, not a person: never cut.
_ROLE_WORDS = {
    "chairman", "chairwoman", "chair", "chairperson", "speaker", "mayor", "president", "commissioner", "councilman",
    "councilwoman", "councilor", "councillor", "clerk", "attorney", "secretary", "treasurer", "manager", "member",
    "resident", "citizen", "public", "unknown", "staff", "official", "vice", "pro", "tem", "dr", "mr", "mrs", "ms",
}  # fmt: skip


def _is_cap(word: str) -> bool:
    return word[:1].isupper()


#: Joins a name already cut while :func:`shorten_names` works, so a later rule can't read "Jane D." plus the next
#: sentence's first word as a new name ("Jane D. Address, ..."); it becomes a space at the end.
_CUT = "\ue000"


def _short(first: str, last: str) -> str:
    return f"{first}{_CUT}{last[0]}."


def _name_run(words: list[str], *, lower_ok: bool) -> tuple[int, int] | None:
    """The span (start, end) of the person's name in ``words``: two or more name words, or None.

    Name words are capitalised (or, after "my name is", a lower-case pair); the run stops at a non-name word. A run
    with a possessive ("Alabama Power's") or a place, body or company word is not a person."""
    run: list[str] = []
    for w in words:
        if w.lower().rstrip(".") in _NOT_NAME_WORDS and not re.fullmatch(_INITIAL, w):
            break
        if not (_is_cap(w) or (lower_ok and not run[1:] and w.isalpha())):
            break
        run.append(w)
        if w.endswith(("'s", "’s")):
            return None
    if len(run) < 2 or any(w in _NOT_SURNAMES for w in run):
        return None
    if re.fullmatch(_INITIAL, run[-1]):  # a trailing initial is the end of a sentence, not a surname
        run.pop()
    return (0, len(run)) if len(run) >= 2 else None


def shorten_names(text: str, known_name: str | None = None) -> str:
    """Cut private people's full names in ``text`` to "First L." (AGENTS.md "Privacy and data ethics").

    - Self-introductions: "my name is / my name's / name's / name is", "I am", "I'm", "this is", "I go by", "call
      me", then the name, with an optional title kept ("my name is Dr. Jane D.") and a repeated first name ("I'm Jane,
      Jane D."). After the "my name is" forms a lower-case pair is a name too. "My last name is Doe" keeps "D.".
    - A greeting, a word to the chair or a "Name:" label, then a full name ending at a comma, a full stop or "from
      <Place>" ("Good evening, Jane D. from Cottondale", "Mr. Chairman, Jane D., I oppose"); a full name opening a
      sentence before "from <Place>" ("Jane D. from District 4").
    - A full name anywhere just before an address, phone or email (scrubbed or not, after a comma, full stop,
      semicolon, "of", "at" or a dash), "here", "speaking", "is my name", "resident of" or "I live".
    - A full name (with optional title, middle name/initial, or suffix) that opens the quote, after a filler word or
      two ("Yes,", "Um,", "Okay.", "Again,", "Sure.", "Yes, ma'am.", "[inaudible]", "..."), ending at punctuation
      (comma, full stop, colon, semicolon, dash), end-of-quote, or "I / I'm / we" ("Jane D. I'm against this.").
    - Another person a speaker names after "my neighbor / husband / wife / friend ..." is cut the same way; a child's
      full name ("my son ...", "my daughter ...") is removed.
    - A name spelled out letter by letter ("J-A-N-E D-O-E") is removed.
    - The surname of every name cut above, and of ``known_name`` (the name the transcript heard for the turn,
      normalised to drop parenthetical notes like "(resident)", trailing punctuation/initials, and leading titles, and
      matched case-insensitively), is cut to its initial wherever else it appears ("I'm Jane D., J. D."), except before
      a street or place word ("Smith Street"); the heard name is also cut in full wherever it appears. A heard name
      that is only a role word ("Chairman") is ignored. A one-word heard name followed by a capitalised word (including
      a possessive like "Jane Doe's family" -> "Jane D.'s family") is a first name, and that surname is cut wherever
      else it appears; heard after a title ("Mr. Doe") or never followed by a surname, the word is cut where it stands
      alone, as a surname may be.

    Name words may be any letters ("LaShonda", "DeLuca", "José Núñez"). A middle name or initial is dropped with the
    surname. A run with a possessive or a place, body or company word ("Tuscaloosa County", "Alabama Power's", "Black
    Lives Matter") is left alone, and so is a run that starts with an ordinary word, title or stock phrase ("I am Very
    Concerned", "Holy Spirit", "Councilman Jones,", "Pastor Smith,", "Roll Tide,", "Great Question,", "Item Five:").
    Shapes still not caught: a private person's full name appearing mid-sentence with no introduction, address cue,
    relation cue, or heard name; and a quote opening with a name followed immediately by an arbitrary non-pronoun
    word and no punctuation."""
    surnames: list[str] = []

    def replace_run(m: re.Match[str], group: str, *, lower_ok: bool, child: bool = False) -> str:
        whole = m.group(0)
        g0 = m.start(group) - m.start()
        words = list(re.finditer(rf"{_INITIAL}|{_TOKEN}", m.group(group)))
        texts = [w.group(0) for w in words]
        span = _name_run(texts, lower_ok=lower_ok)
        if span is None:
            return whole
        first, last = words[span[0]], words[span[1] - 1]
        a, b = g0 + first.start(), g0 + last.end()
        surnames.append(last.group(0))
        if child:
            return whole[:a] + "[name removed]" + whole[b:]
        short = _short(first.group(0), last.group(0))
        rest = whole[b:]
        if rest.startswith(".") or (not rest and m.string[m.end() : m.end() + 1] == "."):
            short = short[:-1]
        return whole[:a] + short + rest

    def intro(m: re.Match[str]) -> str:
        return replace_run(m, "name", lower_ok=bool(m.group("strong")))

    def plain(m: re.Match[str]) -> str:
        return replace_run(m, "name", lower_ok=False)

    def relation(m: re.Match[str]) -> str:
        return replace_run(m, "name", lower_ok=False, child=m.group("rel").lower() in _CHILD)

    def last_name(m: re.Match[str]) -> str:
        sur = m.group("sur")
        if not _is_cap(sur) and not sur.isalpha():
            return m.group(0)
        surnames.append(sur)
        dot = "" if m.string[m.end() : m.end() + 1] == "." else "."
        return m.group("lead") + sur[0] + dot

    def before(m: re.Match[str]) -> str:
        # the pattern may start on an ordinary word ("Thank you Jane Doe here"): use the capitalised words at its end
        words = list(re.finditer(rf"{_INITIAL}|{_TOKEN}", m.group("name")))
        k = len(words)
        while k > 0 and _is_cap(words[k - 1].group(0)) and (
            words[k - 1].group(0).lower() not in _NOT_NAME_WORDS
        ):
            k -= 1
        tail_words = words[k:]
        if len(tail_words) < 2:
            return m.group(0)
        texts = [w.group(0) for w in tail_words]
        span = _name_run(texts, lower_ok=False)
        if span is None or span[1] != len(texts):
            return m.group(0)
        g0 = m.start("name") - m.start()
        a, b = g0 + tail_words[0].start(), g0 + tail_words[-1].end()
        whole = m.group(0)
        surnames.append(texts[-1])
        short = _short(texts[0], texts[-1])
        if whole[b:].startswith("."):  # "Jane Doe. 1234 ..." -> "Jane D. [address removed]", not "Jane D.."
            short = short[:-1]
        return whole[:a] + short + whole[b:]

    text = _SPELLED.sub("[spelled name removed]", text or "")
    text = _INTRO.sub(intro, text)
    text = _LAST_NAME.sub(last_name, text)
    text = _RELATION.sub(relation, text)
    text = _NAME_BEFORE.sub(before, text)
    text = _GREETED.sub(plain, text)
    text = _FROM_START.sub(plain, text)
    text = _OPENS_QUOTE.sub(plain, text)
    heard = re.sub(r"\([^)]*\)", " ", str(known_name or "")).strip()
    heard = re.sub(r"[:;,]+$", "", heard).strip()
    heard_no_title = re.sub(rf"^{_TITLE}\s+", "", heard).strip()
    words = [
        w.rstrip(":;,")
        for w in re.split(r"\s+", heard_no_title)
        if w and w != "-" and w.rstrip(":;,.").lower() not in _ROLE_WORDS
    ]
    # Drop a trailing single-letter initial ("Jane D." -> ["Jane"]) so it acts as a heard first name (#3082).
    if len(words) >= 2 and re.fullmatch(r"[A-Za-z]\.?", words[-1]):
        words.pop()
    if len(words) >= 2:
        # a following full stop is taken into the "L." so "Tracy Etter." doesn't become "Tracy E.."
        full = (
            r"\b(?P<first>"
            + re.escape(words[0])
            + r")"
            + (
                r"\s+" + r"\s+".join(re.escape(w) for w in words[1:-1])
                if len(words) > 2
                else ""
            )
            + r"\s+(?P<last>"
            + re.escape(words[-1])
            + r")\b\.?"
        )
        text = re.sub(
            full,
            lambda m: _short(m.group("first"), m.group("last")),
            text,
            flags=re.IGNORECASE,
        )
        surnames.append(words[-1][0].upper() + words[-1][1:])
    elif len(words) == 1 and len(words[0]) > 1 and bool(re.fullmatch(_TOKEN, words[0])):
        # an earlier rule may already have cut "Jane Doe" to "Jane D.": then "Jane" is the first name too
        found: list[str] = [""] if re.search(rf"\b(?i:{re.escape(words[0])}){_CUT}", text) else []

        def first_then_surname(m: re.Match[str]) -> str:
            sur = m.group("sur")
            poss = ""
            if sur.endswith(("'s", "’s")):
                poss = sur[-2:]
                sur = sur[:-2]
            if (
                not _is_cap(sur)
                or sur.lower() in _NOT_NAME_WORDS
                or sur in _NOT_SURNAMES
            ):
                return m.group(0)
            found.append(sur)
            short = _short(m.group("first"), sur)
            if poss:
                return short + poss
            return short[:-1] if m.string[m.end() : m.end() + 1] == "." else short

        text = re.sub(
            rf"\b(?P<first>(?i:{re.escape(words[0])}))(?:\s+{_INITIAL})?\s+(?P<sur>{_TOKEN})",
            first_then_surname,
            text,
        )
        # Heard with a title ("Mr. Doe") and never followed by a surname, or never followed by a surname at all
        # ("Thank you, Doe."): it may be the surname, so it is cut where it stands alone.
        if found:
            surnames.extend([w for w in found if w])
        else:
            surnames.append(words[0][0].upper() + words[0][1:])
    not_place = r"(?!\s+(?:" + "|".join(sorted(_NOT_SURNAMES | {"Street", "Lane", "Park", "Hall", "Way"})) + r")\b)"
    for sur in dict.fromkeys(surnames):
        # the surname alone ("Ms. Doe", "J. Doe") also identifies the person
        if len(sur) > 1 and _is_cap(sur):
            text = re.sub(rf"\b{re.escape(sur)}\b(?!{_CUT}){not_place}\.?", f"{sur[0]}.", text)
    return text.replace(_CUT, " ")


def private_quote(quote: str, role: str | None, known_name: str | None) -> str:
    """A quote as the page shows it: contact details removed, and for anyone but officials and staff, names cut."""
    text = scrub(quote)
    if str(role or "").lower() in PUBLIC_ROLES:
        return text
    return shorten_names(text, known_name)


def _repo_root() -> Path:
    return Path(os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5]))


@lru_cache(maxsize=1)
def topic_names() -> dict[str, str]:
    """Topic slug (``query_id``) -> name, from the curated topic seed, the same names the site shows."""
    path = _repo_root() / "dbt_project" / "seeds" / "curated_topics.csv"
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return {
                row["query_id"]: row["name"]
                for row in csv.DictReader(fh)
                if row.get("query_id") and row.get("name")
            }
    except OSError as err:
        logger.warning("No topic names ({}): topic chips are left blank", err)
        return {}


def topic_of(slug: str | None) -> str | None:
    """The topic's name for a topic or sub-question slug (``water-fluoridation.p1-fluoridate``), or None."""
    if not slug:
        return None
    return topic_names().get(slug.split(".")[0])


def _latest(paths: list[Path]) -> Path | None:
    return max(paths, key=lambda p: p.name) if paths else None


def collect(cache_root: Path, meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One record per meeting that has a Pass 2 report, ready for the page."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns, tier1_subquestions

    verbs = {slug: verb for _, slug, verb in tier1_subquestions()}
    out = []
    for m in meetings:
        vid = m["video_id"]
        folder = cache_root / vid
        report_path = _latest(list(folder.glob("pass2-*-report.json")))
        if report_path is None:
            continue
        r = json.loads(report_path.read_text())
        t0: dict[str, int] = {}
        heard: dict[str, str] = {}
        transcript = Path(r.get("transcript") or "")
        if transcript.is_file():
            for t in number_turns(parse_turns(transcript.read_text())):
                t0[t.turn_id] = t.t0_sec
                heard[t.turn_id] = t.name
        compare_path = _latest(list(folder.glob("transcribe-*-compare.json")))
        compare = json.loads(compare_path.read_text()) if compare_path else {}
        outcomes = r.get("outcomes") or {}
        problems = r.get("problems") or []
        disagree_notes: dict[str, str] = {}
        for prob in problems:
            if not isinstance(prob, str):
                continue
            m_prob = re.match(r"^([^:]+):\s*(\d+\s+votes disagree\s*\([^)]*\))$", prob.strip())
            if m_prob:
                disagree_notes[m_prob.group(1).strip()] = m_prob.group(2).strip()
        items = []
        for i in r.get("items") or []:
            if not isinstance(i, dict):
                continue
            item_id = str(i.get("item_id"))
            outcome = outcomes.get(item_id, "no_vote")
            items.append(
                {
                    "title": str(
                        i.get("title") or ""
                    ),  # agenda items are public business, not speech
                    "citation": i.get("citation"),
                    "type": i.get("legislation_type"),
                    "topic": topic_of(i.get("topic_id")),
                    "outcome": outcome,
                    "outcome_note": disagree_notes.get(item_id) if outcome == "unclear" else None,
                    "t": t0.get(str(i.get("turn_id"))),
                }
            )
        sides = [
            {
                "topic": topic_of(s.get("proposition_slug")),
                "question": verbs.get(
                    str(s.get("proposition_slug")), s.get("proposition_slug")
                ),
                "side": s.get("side"),
                "role": s.get("role"),
                "t": s.get("t0_sec"),
                "quote": private_quote(
                    str(s.get("quote") or ""),
                    s.get("role"),
                    heard.get(str(s.get("turn_id"))),
                ),
            }
            for s in r.get("sides_kept") or []
            if not s.get("flagged")
        ]
        summary = r.get("summary") or {}
        meeting = r.get("meeting") or {}
        out.append(
            {
                "video_id": vid,
                "place": m.get("place"),
                "date": str(m.get("date")),
                "title": m.get("title") or "",
                "minutes": m.get("minutes"),
                "body": meeting.get("body_heard"),
                "summary_title": summary.get("title"),
                "summary": scrub(str(summary.get("text") or "")),
                "passed": r.get("passed"),
                "problems": r.get("problems") or [],
                "model": r.get("model_used"),
                "cost": r.get("cost_usd"),
                "recall": compare.get("word_recall"),
                "match": compare.get("match_rate"),
                "check_passed": compare.get("passed"),
                "items": items,
                "sides": sides,
                "missed": [
                    scrub(str(x.get("what") or ""))
                    for x in r.get("missed_items_audit") or []
                    if isinstance(x, dict)
                ],
            }
        )
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def render(records: list[dict[str, Any]], *, title: str, spent_total: float) -> str:
    template = (Path(__file__).with_name("pass2_review_template.html")).read_text()
    payload = json.dumps(
        {"meetings": records, "spent_total": spent_total}, ensure_ascii=False
    )
    payload = payload.replace("</", "<\\/")  # never close the script tag from data
    return template.replace("__TITLE__", title).replace("__DATA__", payload)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.gemini.pass2_review", description=__doc__.split("\n\n")[0]
    )
    ap.add_argument(
        "--meetings",
        nargs="+",
        required=True,
        help="meeting list JSON files the batch ran from",
    )
    ap.add_argument("--cache", default="data/cache/gemini_audio")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Alabama meetings, 2026")
    ns = ap.parse_args(argv)
    meetings: list[dict[str, Any]] = []
    for f in ns.meetings:
        meetings.extend(json.loads(Path(f).read_text()))
    cache = Path(ns.cache)
    records = collect(cache, meetings)
    from llm.gemini.audio_extract import spent_on_disk

    # Everything paid for these meetings, Gemini and Claude, from the saved replies (each paid call once).
    spent = spent_on_disk([m["video_id"] for m in records])
    out = Path(ns.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(records, title=ns.title, spent_total=spent))
    logger.success("{} meetings written to {}", len(records), out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
