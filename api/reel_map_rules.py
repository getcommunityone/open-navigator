"""What the Topic map of Reels may show of a decision's people and place (#5525). Pure, so it is tested without a mock.

**People.** Only someone recorded with a public office is shown. Someone recorded without one is a resident as far as we know
and is never listed, whoever's surname they share; nor is a child, a candidate, a former official, or the chair of a private
group (AGENTS.md, "Privacy and data ethics"). The names come from an AI reading of captions, which mishears them. A name that
matches one current official of that office on the town's roster is shown as the roster spells it. For the rest,
``api/reel_officials.py`` decides over the whole meeting what may be shown as heard (#5623).

**Places.** A road or a crossing can be shown. An address with a house number could be somebody's home, so it is shown only
when the headline is about a business or public building on that site, the site's own privacy filter would keep it, and the
address lookup found it inside the town. Anything the rules can't read counts as a house number.
"""

from __future__ import annotations

import difflib
import math
import re
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from core_lib.privacy.names import ADDRESS_MASK

from api.privacy_redaction import redact_text
from api.routes.decision_people import MINOR_TOKENS, parse_slug


def word_set(words: str) -> frozenset[str]:
    return frozenset(words.split())


# (words in a speaker slug) -> (the office as shown, the roster titles it can match). Longest first. Elected members and
# the heads who speak for a government: "staff", "police", "officer" and "director" are used for anyone who works there.
_OFFICES: tuple[tuple[tuple[str, ...], str, str | None], ...] = (
    (("mayor", "pro", "tem"), "Mayor pro tem", "deputy mayor"),
    (("city", "council", "member"), "Council member", "council"),
    (("select", "board", "member"), "Select board member", "select board"),
    (("deputy", "mayor"), "Deputy mayor", "deputy mayor"),
    (("vice", "mayor"), "Vice mayor", "deputy mayor"),
    (("council", "president"), "Council president", "council"),
    (("council", "member"), "Council member", "council"),
    (("select", "board"), "Select board member", "select board"),
    (("county", "commissioner"), "Commissioner", "commissioner"),
    (("vice", "chair"), "Vice chair", None),
    (("city", "manager"), "City manager", None),
    (("town", "manager"), "Town manager", None),
    (("county", "manager"), "County manager", None),
    (("city", "administrator"), "City administrator", None),
    (("town", "administrator"), "Town administrator", None),
    (("county", "administrator"), "County administrator", None),
    (("city", "attorney"), "City attorney", None),
    (("town", "attorney"), "Town attorney", None),
    (("county", "attorney"), "County attorney", None),
    (("city", "clerk"), "City clerk", None),
    (("town", "clerk"), "Town clerk", None),
    (("county", "clerk"), "County clerk", None),
    (("police", "chief"), "Police chief", None),
    (("fire", "chief"), "Fire chief", None),
    (("mayor",), "Mayor", "mayor"),
    *(((w,), "Council member", "council") for w in (
        "councilmember", "councilman", "councilwoman", "councilor", "councillor", "alderman", "alderwoman", "alderperson",
    )),
    *(((w,), "Select board member", "select board") for w in ("selectman", "selectwoman")),
    (("commissioner",), "Commissioner", "commissioner"),
    (("supervisor",), "Supervisor", "supervisor"),
    *(((w,), "Chair", None) for w in ("chair", "chairman", "chairwoman", "chairperson")),
    (("sheriff",), "Sheriff", None),
)  # fmt: skip
#: These before or after an office make it somebody else's: "assistant city manager", "former mayor", "mayoral candidate".
_NOT_THE_OFFICE = word_set(
    "former ex past retired emeritus elect candidate candidates assistant aide spouse wife husband son daughter mother father parent "
    "resident residents citizen neighbor owner applicant"
)  # fmt: skip
#: A chair of one of these leads a private group, not a public body: "chair_friends_of_the_library". Naming that person
#: would tie a resident to a faith or a cause.
_PRIVATE_GROUP = word_set(
    "alliance association campaign chamber church citizens climate club coalition congregation corporation democratic foundation friends "
    "grace group hoa homeowners inc justice league llc ministry mosque neighborhood nonprofit pac parish party protect "
    "republican rotary sanctuary save society synagogue temple union uu"
)  # fmt: skip
_ROSTER_FAMILIES: tuple[tuple[str, str], ...] = (
    (r"^mayor$", "mayor"),
    (r"^((vice|deputy) mayor|mayor pro tem)", "deputy mayor"),
    (r"^((city|town|county) )?(council|alder)", "council"),
    (r"^select", "select board"),
    (r"^(county )?commissioner", "commissioner"),
    (r"^(county )?supervisor", "supervisor"),
)
#: How close a heard name must be to the roster's: "Jim Farrell" for "Jim Ferrell" is, another person's name isn't.
_SAME_NAME = 0.85


class Office(NamedTuple):
    #: The office as shown.
    label: str
    #: The roster titles it can match.
    family: str | None
    #: Where its words are in the slug.
    start: int
    end: int


def find_office(slug: str) -> Office | None:
    """The office recorded for one speaker, or None: a resident, a child, or somebody else's office."""
    words = [w for w in str(slug).lower().split("_") if w]
    if any(w in MINOR_TOKENS or w in _NOT_THE_OFFICE for w in words):
        return None
    for i in range(len(words)):
        for phrase, label, family in _OFFICES:
            end = i + len(phrase)
            if tuple(words[i:end]) != phrase:
                continue
            # A deputy city manager isn't the city manager. "Deputy mayor" is an office of its own, found first.
            someone_else = i and words[i - 1] == "deputy"
            private = label in ("Chair", "Vice chair") and _PRIVATE_GROUP & set(words)
            return None if someone_else or private else Office(label, family, i, end)
    return None


def _plain(name: str) -> list[str]:
    words = re.findall(r"[^\W\d_]+", name.lower())
    return [w for w in words if w not in ("jr", "sr", "ii", "iii", "iv")]


def on_roster(
    slug: str, family: str | None, town: str | None, roster: Iterable[Mapping[str, Any]]
) -> str | None:
    """The one official of this office whose name this is, as the roster spells it. None when none or several fit."""
    spoken = parse_slug(slug, town)
    if family is None or spoken is None or spoken.minor:
        return None
    heard = [w for w in spoken.name_tokens if w not in ("jr", "sr")]
    found: set[str] = set()
    for r in roster:
        title = str(r["title"] or "").lower().strip()
        if not any(f == family and re.match(rx, title) for rx, f in _ROSTER_FAMILIES):
            continue
        name = _plain(str(r["full_name"] or ""))
        if len(name) < 2 or not heard:
            continue
        if len(heard) == 1:
            same = heard[0] == name[-1]
        else:
            pair = f"{name[0]} {name[-1]}"
            same = (
                difflib.SequenceMatcher(None, f"{heard[0]} {heard[-1]}", pair).ratio()
                >= _SAME_NAME
            )
        if same:
            found.add(" ".join(str(r["full_name"]).split()))
    return found.pop() if len(found) == 1 else None


def speakers_of(views: Any, speaker_ids: Any) -> list[str]:
    """Every speaker slug a decision's record holds: who held each view, then who else spoke."""
    views = views if isinstance(views, dict) else {}
    counters = views.get("counter_views")
    sides = [views.get("dominant_view"), *(counters if isinstance(counters, list) else [])]  # fmt: skip
    held = [s.get("held_by") for s in sides if isinstance(s, dict)]
    return [str(x) for part in (*held, speaker_ids) if isinstance(part, list) for x in part]  # fmt: skip


def in_town(row: Mapping[str, Any]) -> bool:
    """Whether the coordinates are near enough to the town's own point to be in it: within twice the radius of a circle
    of the town's area. False when we can't check. The address lookup can match the same street in the next town (#5528)."""
    needed = ("latitude", "longitude", "town_latitude", "town_longitude", "town_area")
    if any(row[k] is None for k in needed):
        return False
    lat, lon, town_lat, town_lon, area = (float(row[k]) for k in needed)
    miles_per_degree = 69.0
    north = (lat - town_lat) * miles_per_degree
    east = (lon - town_lon) * miles_per_degree * math.cos(math.radians(town_lat))
    return math.hypot(north, east) <= 2 * math.sqrt(area / math.pi)


# A number that is part of a road's own name: "9th Avenue", "South 316th", "Highway 136", "I-5", "SR 99".
_ROAD_NUMBER = re.compile(
    r"\b\d+(?:st|nd|rd|th)\b|\b(?:interstate|i|us|u\.s\.|sr|state\s+route|state\s+road|route|rte|highway|hwy|county\s+road|cr)[\s-]*\d+[a-z]?\b",
    re.IGNORECASE,
)
_NUMBER_WORDS = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundred)"
# A number left over, a number written out before a name, or a word for one property.
_ONE_PROPERTY = re.compile(
    rf"\d|\b{_NUMBER_WORDS}\s+[a-z]|\b(?:unit|lot|apt|apartments?|suite|parcel|property|residence|house|home|estate|farm|ranch|trailer)\b",
    re.IGNORECASE,
)
# A business or public building the headline itself is about. Not "bank", "school" or "church" on their own: "a bank loan"
# and "next to the school" are about somewhere else.
_BUSINESS_SITE = re.compile(
    r"\b(?:restaurant|bar\s+and\s+grill|grill|tavern|pub|brewery|cafe|store|supermarket|shop|mart|hotel|motel|warehouse|"
    r"headquarters|industrial|factory|offices|supply\s+company|car\s+wash|gas\s+station|dealership|city\s+hall|town\s+hall|"
    r"library|fire\s+station|police\s+station|courthouse|bar)\b",
    re.IGNORECASE,
)
# The address may be the one next door, or a home in trouble.
_NOT_THIS_SITE = re.compile(
    r"\b(?:next\s+to|near|beside|behind|adjacent|adjoining|abutting|across\s+from|above|demolition|demolish|blight\w*|lien|liens|"
    r"nuisance|foreclos\w*|evict\w*|fire-damaged|unpaid|in-law|dwelling|variance|resident\w*)\b",
    re.IGNORECASE,
)


def may_show(row: Mapping[str, Any]) -> bool:
    """Whether a decision's address may be served beside its headline (privacy-and-data-ethics.md, "Names and addresses in
    quoted meeting text"). It fails closed: an address the rules can't read as a road is treated as one property."""
    label, headline = str(row["place_label"]), str(row["headline"] or "")
    sentence = redact_text(
        f"{headline} at {label}", row["state_code"], row["jurisdiction_name"], school=False
    )  # fmt: skip
    if ADDRESS_MASK in (sentence or ADDRESS_MASK):
        # The headline's own address is masked, and the map must not give it back.
        return False
    # An approximate place is a home's area (#5560): one property, whatever its label says.
    if not row.get("location_is_approximate") and not _ONE_PROPERTY.search(_ROAD_NUMBER.sub(" ", label)):
        return True
    said = redact_text(row["decision_statement"], row["state_code"], row["jurisdiction_name"], school=False)  # fmt: skip
    if ADDRESS_MASK in (said or ""):
        # The decision's own page hides an address in its sentence, so the map doesn't pin one (#5543).
        return False
    about_the_site = _BUSINESS_SITE.search(headline) and not _NOT_THIS_SITE.search(headline)  # fmt: skip
    return bool(about_the_site) and in_town(row)
