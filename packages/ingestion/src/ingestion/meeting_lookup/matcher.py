"""Match parsed meeting mentions to our catalog (#3422): pure rules, the database is passed in as callables.

Place: the state's government jurisdictions by whole-name match (a county is "<Name> County"; a body that says
"County" picks the county, any other body the city or town). ``ingestion.news.paste.PlaceIndex`` is not used: it drops
every name two places share, and "Montgomery" is both a county and a city. Meetings: within 3 days of a single date,
or every meeting in a month range (capped at 10), with the body's words in the title when a body is given.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from ingestion.meeting_lookup.parser import Mention

DAY_WINDOW = 3
RANGE_CAP = 10
GENERIC_BODY_WORDS = frozenset(
    {
        "city",
        "county",
        "town",
        "village",
        "borough",
        "of",
        "the",
        "board",
        "metro",
        "common",
        "and",
        "meeting",
    }
)
# Words that say a title names a meeting, for a body with no word of its own left (#3436).
MEETING_TITLE_WORDS = (
    "meeting",
    "council",
    "commission",
    "session",
    "hearing",
    "committee",
    "board",
)
# Videos about a meeting rather than of it: recaps, briefings, promos (#3436).
NON_MEETING_TITLE = re.compile(
    r"\b(?:recaps?|highlights|promo|trailer|interview|podcast"
    r"|(?:press|news) conference|(?:media|press) briefing)\b"
)


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    name: str
    jurisdiction_type: str  # county, city or town


@dataclass(frozen=True)
class Candidate:
    video_id: str
    event_date: date
    title: str
    jurisdiction_id: str
    minutes: int | None = None
    has_transcript: bool = False
    already_read: bool = False


@dataclass(frozen=True)
class Match:
    """One result row: ``video_id`` is None for 'not found', with ``basis`` saying why."""

    place: Place | None
    video_id: str | None
    basis: str
    candidate: Candidate | None = None


def _base(name: str) -> str:
    """The bare place name: 'City of X', 'X County', 'X Parish', and Alaska's 'X Municipality', 'X Census Area',
    'City and Borough of X' / 'X City and Borough' (and the census's cut-off 'X city and') all give 'x' (#3440)."""
    s = re.sub(r"\s+", " ", (name or "").lower()).strip()
    s = re.sub(
        r"^(?:city and borough|municipality|city|town|village|borough) of\s+", "", s
    )
    return re.sub(
        r"\s+(?:city and borough|city and|census area|municipality|county|parish|city|town|village|borough)$",
        "",
        s,
    ).strip()


def resolve_place(
    place_text: str, body: str | None, places: Sequence[Place]
) -> tuple[Place | None, str]:
    """(place, basis). Basis is 'place' on success, else 'no_place' or 'ambiguous_place'."""
    text = re.sub(
        r",\s*[A-Za-z .]+$", "", place_text or ""
    ).strip()  # drop ", Alabama" / ", AL"
    wants_county = bool(
        re.search(r"\bcount(?:y|ies)\b", (text + " " + (body or "")), re.IGNORECASE)
    ) or bool(re.search(r"\bparish\b", body or "", re.IGNORECASE))
    base = _base(text)
    if not base:
        return None, "no_place"
    hits = [p for p in places if _base(p.name) == base]
    if wants_county:
        hits = [p for p in hits if p.jurisdiction_type == "county"]
    elif any(p.jurisdiction_type != "county" for p in hits):
        hits = [p for p in hits if p.jurisdiction_type != "county"]
    ids = {p.jurisdiction_id for p in hits}
    if not ids:
        return None, "no_place"
    if len(ids) > 1:
        return None, "ambiguous_place"
    return hits[0], "place"


def body_keywords(body: str | None, place_name: str | None = None) -> list[str]:
    """The body's own words: not generic ones, and not the place's name ("Birmingham City Council" -> council)."""
    own = set(re.findall(r"[a-z]+", (place_name or "").lower()))
    return [
        w
        for w in re.findall(r"[a-z]+", (body or "").lower())
        if w not in GENERIC_BODY_WORDS and w not in own and len(w) > 2
    ]


def title_fits_body(
    title: str, body: str | None, place_name: str | None = None
) -> bool:
    low = (title or "").lower()
    if NON_MEETING_TITLE.search(low):
        return False
    if not body:
        return True
    kws = body_keywords(body, place_name)
    if not kws:
        return any(w in low for w in MEETING_TITLE_WORDS)
    return any(k in low or (k.endswith("s") and k[:-1] in low) for k in kws)


def body_rank(title: str, body: str | None) -> int:
    """0: the title is the body's meeting ("City Council Meeting", "City Council Regular Meeting"); 1: it holds the
    body's whole phrase ("City Council Committee Meeting"); 2: only a word of it ("Pre-Council Briefing")."""

    def norm(x: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (x or "").lower()).strip()

    phrase, low = norm(body or ""), norm(title)
    if not phrase or phrase not in low:
        return 2
    return (
        0
        if re.search(rf"\b{re.escape(phrase)} (?:(?:regular|special) )?meeting\b", low)
        else 1
    )


def window(m: Mention) -> tuple[date, date] | None:
    if m.date_from is None or m.date_to is None:
        return None
    if m.is_range:
        return m.date_from, m.date_to
    return m.date_from - timedelta(days=DAY_WINDOW), m.date_to + timedelta(
        days=DAY_WINDOW
    )


def match_mention(
    m: Mention,
    places: Sequence[Place],
    fetch: Callable[[str, date, date], list[Candidate]],
) -> list[Match]:
    """Every result row for one mention. ``fetch(jurisdiction_id, from, to)`` lists the catalog's meetings."""
    place, basis = resolve_place(m.place_text, m.body_text, places)
    if place is None:
        return [Match(None, None, basis)]
    win = window(m)
    if win is None:
        return [Match(place, None, "no_date")]
    cands = fetch(place.jurisdiction_id, win[0], win[1])
    if not cands:
        return [Match(place, None, "no_meeting_in_window")]
    fits = [c for c in cands if title_fits_body(c.title, m.body_text, place.name)]
    if not fits:
        return [Match(place, None, "no_body_match")]
    if m.is_range:
        fits = sorted(fits, key=lambda c: c.event_date, reverse=True)[:RANGE_CAP]
        return [
            Match(place, c.video_id, "range_body" if m.body_text else "range", c)
            for c in fits
        ]
    target = m.date_from
    best = min(
        fits,
        key=lambda c: (
            body_rank(c.title, m.body_text),
            abs((c.event_date - target).days),
            c.video_id,
        ),
    )
    kind = "date_exact" if best.event_date == target else "date_near"
    return [Match(place, best.video_id, kind + ("_body" if m.body_text else ""), best)]
