"""
Detect a YouTube channel (or video) title that names a different government than
the jurisdiction it is being assigned to.

Why (#514, #515): discovery attributed channels by name alone.

* #515: the YouTube API name search for Bartow County, GA searched the bare word
  "Bartow" and accepted ``@CityOfBartow`` (City of Bartow, FL) at confidence 0.95.
* #514: a Valdosta, GA citizen-media channel whose videos are titled "BROOKS COUNTY
  BOARD OF COMMISSIONERS ...", "QUITMAN CITY COUNCIL ..." was filed under Gordon
  and Douglas, GA because LocalView had listed it under those places years earlier.

In both cases the stored channel title was the jurisdiction's *own* name (a loader
fallback), which then read as a government signal to verification. This module
supplies the guard used by name-based discovery (``pattern_match`` handle guesses
and ``youtube_api`` name search) and by the golden-channel gate: a channel whose
title or handle names another county, another city or another state is not assigned
on name evidence alone. Website-linked and domain-search channels are unaffected,
since they carry their own proof.

Pure functions only: no network, no database.

CLI (read-only scan of the warehouse, see ``main``)::

    python -m scrapers.discovery.channel_government_mismatch --min-videos 5
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence
from urllib.parse import urlparse

STATE_NAMES: dict[str, str] = {
    "AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas",
    "CA": "california", "CO": "colorado", "CT": "connecticut", "DE": "delaware",
    "DC": "district of columbia", "FL": "florida", "GA": "georgia", "HI": "hawaii",
    "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas",
    "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland",
    "MA": "massachusetts", "MI": "michigan", "MN": "minnesota", "MS": "mississippi",
    "MO": "missouri", "MT": "montana", "NE": "nebraska", "NV": "nevada",
    "NH": "new hampshire", "NJ": "new jersey", "NM": "new mexico", "NY": "new york",
    "NC": "north carolina", "ND": "north dakota", "OH": "ohio", "OK": "oklahoma",
    "OR": "oregon", "PA": "pennsylvania", "RI": "rhode island", "SC": "south carolina",
    "SD": "south dakota", "TN": "tennessee", "TX": "texas", "UT": "utah",
    "VT": "vermont", "VA": "virginia", "WA": "washington", "WV": "west virginia",
    "WI": "wisconsin", "WY": "wyoming",
}

# Full names that are too often something else (George Washington, Washington
# Street, Indiana County PA, Delaware County OH ...) to count as a state mention.
_AMBIGUOUS_STATE_NAMES = frozenset({"washington", "indiana", "delaware", "iowa", "ohio"})

# Two-letter codes that are also English words in all-caps titles (", IN THE ...").
_AMBIGUOUS_STATE_CODES = frozenset({"IN", "OR", "ME", "OK", "HI", "DE", "PA", "MA", "LA", "CO", "ID", "OH", "NE"})

# Words that end up in front of "County" / "City Council" without being a place.
_NOT_A_PLACE = frozenset(
    {
        "the", "a", "an", "this", "that", "our", "your", "their", "its", "each",
        "every", "per", "same", "local", "rural", "neighboring", "neighbouring",
        "other", "whole", "entire", "special", "regular", "joint", "called",
        "full", "new", "old", "and", "of", "for", "to", "in", "at", "on", "vs",
        "with", "by", "from", "meeting", "council", "commission", "board",
        "county", "city", "town", "village", "school", "public", "state",
        "district", "monthly", "annual", "weekly", "work", "session", "budget",
        "is", "are", "was", "were", "has", "have", "will", "can", "which", "that",
    }
)

_WORD = r"[a-z][a-z.'\-]*"
_COUNTY_RE = re.compile(rf"\b((?:{_WORD}\s+)?{_WORD})\s+county\b", re.I)
_COUNTY_OF_RE = re.compile(rf"\bcounty\s+of\s+({_WORD})", re.I)
_CITY_OF_RE = re.compile(rf"\b(?:city|town|village)\s+of\s+({_WORD}(?:\s+{_WORD})?)", re.I)
_CITY_BODY_RE = re.compile(
    rf"\b({_WORD})(?:\s*,\s*[a-z]{{2}}\.?)?\s+(?:city\s+(?:council|commission)|town\s+council)\b",
    re.I,
)
_COUNTY_BODY_RE = re.compile(
    r"\bcounty\s+(?:board\s+of\s+commissioners|commission(?:ers)?|board\s+of\s+supervisors)\b",
    re.I,
)
# Case-sensitive on purpose: ", GA" / ", FL." in the original text.
_STATE_ABBR_RE = re.compile(r",\s*([A-Z]{2})\b")
_CAMEL_RE = re.compile(r"(?<=[a-z])(?=[A-Z])")
_HANDLE_RE = re.compile(r"youtube\.com/@([A-Za-z0-9_.\-]+)", re.I)


@dataclass(frozen=True)
class NamedGovernments:
    """Governments a piece of text names (lower-case place names)."""

    counties: frozenset[str]
    cities: frozenset[str]
    states: frozenset[str]
    names_county_body: bool


def _norm(name: str) -> str:
    cleaned = re.sub(r"['’]s\b", "", (name or "").lower())
    name_norm = re.sub(r"[^a-z' ]+", " ", cleaned.replace("-", " "))
    return re.sub(r"\s+", " ", name_norm).strip()


def _place(raw: str) -> Optional[str]:
    """Normalize a captured place name; None when it is not a place word."""
    words = [w for w in _norm(raw).split() if w]
    # "valdosta lowndes" from "Valdosta-Lowndes County": the county is the last word.
    while words and words[0] in _NOT_A_PLACE:
        words = words[1:]
    if not words or words[-1] in _NOT_A_PLACE:
        return None
    if " ".join(words) in STATE_NAMES.values() or (len(words) == 1 and len(words[0]) <= 2):
        return None
    return " ".join(words)


def _names_match(candidate: str, target: str) -> bool:
    """'regular brooks' matches 'brooks'; 'long' matches 'long beach'."""
    if not candidate or not target:
        return False
    return (
        candidate == target
        or candidate.endswith(" " + target)
        or target.endswith(" " + candidate)
        or target.startswith(candidate + " ")
        or candidate.startswith(target + " ")
    )


def handle_text(channel_url: str) -> str:
    """'https://www.youtube.com/@CityOfBartow' -> 'City Of Bartow' (else '')."""
    m = _HANDLE_RE.search(channel_url or "")
    if not m:
        return ""
    return _CAMEL_RE.sub(" ", m.group(1)).replace("_", " ").replace(".", " ").strip()


def named_governments(text: str) -> NamedGovernments:
    """Extract the counties, cities and states *text* names."""
    text = text or ""
    counties: set[str] = set()
    for m in _COUNTY_RE.finditer(text):
        place = _place(m.group(1))
        if place:
            # May keep a leading word ("valdosta lowndes"); _names_match compares
            # on the trailing words, so "lowndes" still matches.
            counties.add(place)
    for m in _COUNTY_OF_RE.finditer(text):
        place = _place(m.group(1))
        if place:
            counties.add(place)
    cities: set[str] = set()
    for m in _CITY_OF_RE.finditer(text):
        raw = m.group(1).split()
        place = _place(raw[0]) if raw else None
        if place:
            cities.add(place)
    for m in _CITY_BODY_RE.finditer(text):
        place = _place(m.group(1))
        if place:
            cities.add(place)
    states: set[str] = set()
    low = f" {_norm(text)} "
    for code, name in STATE_NAMES.items():
        if name in _AMBIGUOUS_STATE_NAMES:
            continue
        if f" {name} " in low and f" {name} county " not in low:
            states.add(code)
    for m in _STATE_ABBR_RE.finditer(text):
        code = m.group(1)
        if code in STATE_NAMES and code not in _AMBIGUOUS_STATE_CODES:
            states.add(code)
    return NamedGovernments(
        counties=frozenset(counties),
        cities=frozenset(cities),
        states=frozenset(states),
        names_county_body=bool(_COUNTY_BODY_RE.search(text)),
    )


def _target_token(jurisdiction_name: str) -> str:
    name = _norm(jurisdiction_name)
    for suffix in (" county", " parish", " borough", " city", " town", " village", " township"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    for prefix in ("city of ", "town of ", "village of ", "county of "):
        if name.startswith(prefix):
            name = name[len(prefix):]
    return name.strip()


def title_names_other_government(
    title: str,
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str = "",
    channel_url: str = "",
) -> Optional[str]:
    """
    Return a reason when *title* (plus the channel's @handle, if given) names a
    government other than the target jurisdiction; ``None`` when it names the target
    or names no government at all.

    Reasons: ``names_other_state``, ``names_other_county``, ``names_city_not_county``,
    ``names_other_city``, ``names_county_government``.
    """
    text = " ".join(t for t in (title or "", handle_text(channel_url)) if t)
    if not text.strip():
        return None
    named = named_governments(text)
    target = _target_token(jurisdiction_name)
    jtype = (jurisdiction_type or "").strip().lower()
    state = (state_code or "").strip().upper()

    # A place named like a state (Oregon WI, Nevada IA, California City CA) names
    # that state every time it names itself.
    other_states = {
        code for code in named.states
        if code != state and not _names_match(STATE_NAMES[code], target)
        and STATE_NAMES[code] not in target.split()
    }
    if state and other_states:
        return "names_other_state"

    county_match = any(_names_match(c, target) for c in named.counties)
    city_match = any(_names_match(c, target) for c in named.cities)

    if jtype == "county":
        if county_match:
            return None
        if named.counties:
            return "names_other_county"
        if named.cities:
            return "names_city_not_county"
        return None

    if jtype in ("municipality", "city", "town", "village", "township"):
        if city_match:
            return None
        if named.cities:
            return "names_other_city"
        if named.names_county_body and named.counties:
            return "names_county_government"
        return None

    return None


def title_names_jurisdiction(
    title: str,
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
) -> bool:
    """True when *title* names this jurisdiction as a government (e.g. "Hamilton City
    Council ..." names Hamilton; "Bear Creek Christmas Parade" names nobody)."""
    named = named_governments(title or "")
    target = _target_token(jurisdiction_name or "")
    if not target:
        return False
    jtype = (jurisdiction_type or "").strip().lower()
    pool = named.counties if jtype == "county" else named.cities
    return any(_names_match(c, target) for c in pool)


def split_videos_naming_other_government(
    videos: Iterable[dict],
    *,
    jurisdiction_name: Optional[str],
    jurisdiction_type: str,
    state_code: str = "",
    siblings: Iterable[dict] = (),
) -> tuple[list[dict], list[tuple[dict, str]]]:
    """
    Split a shared channel's videos into ``(kept, skipped)`` for one jurisdiction (#777).

    A channel can serve several governments: a county news channel posts every
    town's council meetings (``49 County News.Net`` covers seven Marion County, AL
    towns). The loader filed every new video under the jurisdiction being
    refreshed, so Hamilton's meetings landed under Winfield.

    *siblings* are the other jurisdictions linked to the same channel (dicts with
    ``jurisdiction_id``, ``name``, ``jurisdiction_type``, ``state_code``). A video is
    skipped only when its title names another government **and** names exactly one
    sibling (``pick_named_sibling``): that sibling's refresh files it. ``skipped``
    holds ``(video, sibling jurisdiction_id)``. Everything else is kept, so a
    channel linked to one jurisdiction loses nothing, and a title naming a
    government that is not linked to the channel (a city channel posting county
    commission meetings) stays where it was.
    """
    sibs = list(siblings)
    kept: list[dict] = []
    skipped: list[tuple[dict, str]] = []
    for video in videos:
        title = video.get("title") or ""
        target = None
        if sibs and jurisdiction_name and title_names_other_government(
            title,
            jurisdiction_name=jurisdiction_name,
            jurisdiction_type=jurisdiction_type,
            state_code=state_code,
        ):
            target = pick_named_sibling(title, sibs)
        if target:
            skipped.append((video, target["jurisdiction_id"]))
        else:
            kept.append(video)
    return kept, skipped


def pick_named_sibling(title: str, siblings: Iterable[dict]) -> Optional[dict]:
    """
    Among the jurisdictions that share a channel (dicts with ``name``,
    ``jurisdiction_type``, ``state_code``), return the single one *title* names
    and does not contradict; ``None`` when none or more than one qualifies.
    Used to move a misfiled video to the sibling its title is about (#777).
    """
    hits = [
        s for s in siblings
        if title_names_jurisdiction(
            title, jurisdiction_name=s.get("name") or "", jurisdiction_type=s.get("jurisdiction_type") or ""
        )
        and not title_names_other_government(
            title,
            jurisdiction_name=s.get("name") or "",
            jurisdiction_type=s.get("jurisdiction_type") or "",
            state_code=s.get("state_code") or "",
        )
    ]
    return hits[0] if len(hits) == 1 else None


def real_channel_title(channel_title: Optional[str], jurisdiction_name: Optional[str]) -> Optional[str]:
    """
    The channel's own title, or ``None`` when *channel_title* is just the
    jurisdiction's name. The channel queries fill ``channel_title`` with the
    jurisdiction name when the real title is unknown; storing that in the channel
    catalog makes any channel look like the jurisdiction's own (#514, #515).
    """
    title = (channel_title or "").strip()
    if not title or title.lower() == "unknown channel":
        return None
    if jurisdiction_name and title.lower() == jurisdiction_name.strip().lower():
        return None
    return title


def channel_videos_name_other_government(
    video_titles: Iterable[str],
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str = "",
    min_named: int = 3,
    min_share: float = 0.6,
) -> Optional[tuple[int, int, int]]:
    """
    Video-level consistency check used by the scan: among titles that name *any*
    government, return ``(n_titles, n_named, n_other)`` when at least *min_named*
    name one and at least *min_share* of those name a government other than the
    filed jurisdiction; else ``None``.
    """
    n_titles = n_named = n_other = 0
    for t in video_titles:
        n_titles += 1
        named = named_governments(t or "")
        if not (named.counties or named.cities or named.states):
            continue
        n_named += 1
        if title_names_other_government(
            t,
            jurisdiction_name=jurisdiction_name,
            jurisdiction_type=jurisdiction_type,
            state_code=state_code,
        ):
            n_other += 1
    if n_named >= min_named and n_other / n_named >= min_share:
        return n_titles, n_named, n_other
    return None


_SCAN_SQL = """
    SELECT b.channel_id, b.jurisdiction_id, j.name, j.jurisdiction_type, j.state_code,
           array_agg(b.title ORDER BY b.video_id) AS titles,
           c.channel_description,
           c.channel_external_links
    FROM bronze.bronze_event_youtube b
    JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id
    LEFT JOIN bronze.bronze_events_channels c ON c.channel_id = b.channel_id
    WHERE b.channel_id IS NOT NULL AND b.title IS NOT NULL
    GROUP BY 1, 2, 3, 4, 5, 7, 8
    HAVING count(*) >= %s
"""

_JURISDICTION_INDEX_SQL = """
    SELECT jurisdiction_id, name, jurisdiction_type, state_code, website_url
    FROM public.jurisdictions
    WHERE jurisdiction_id IS NOT NULL AND name IS NOT NULL
"""

_STATE_NAME_TO_CODE: dict[str, str] = {name: code for code, name in STATE_NAMES.items()}
_STATE_CODES_ALTERNATION = "|".join(sorted(STATE_NAMES.keys()))
_STATE_NAMES_ALTERNATION = "|".join(
    sorted((re.escape(n) for n in STATE_NAMES.values()), key=len, reverse=True)
)
_STATE_QUALIFIER_RE = rf"(?:({_STATE_CODES_ALTERNATION})\b|({_STATE_NAMES_ALTERNATION})\b)"

_DESC_CITY_OF_STATE_RE = re.compile(
    rf"\b(city|town|village|borough)\s+of\s+({_WORD}(?:\s+{_WORD}){{0,2}})\s*,\s*{_STATE_QUALIFIER_RE}",
    re.I,
)
_DESC_COUNTY_OF_STATE_RE = re.compile(
    rf"\b(county)\s+of\s+({_WORD}(?:\s+{_WORD}){{0,2}})\s*,\s*{_STATE_QUALIFIER_RE}",
    re.I,
)
_DESC_PLACE_COUNTY_STATE_RE = re.compile(
    rf"\b({_WORD}(?:\s+{_WORD}){{0,2}})\s+(county)\s*,\s*{_STATE_QUALIFIER_RE}",
    re.I,
)
_DESC_CITY_OF_RE = re.compile(
    rf"\b(city|town|village|borough)[ \t]+of[ \t]+({_WORD}(?:[ \t]+{_WORD}){{0,2}})",
    re.I,
)
_DESC_COUNTY_OF_RE = re.compile(
    rf"\b(county)[ \t]+of[ \t]+({_WORD}(?:[ \t]+{_WORD}){{0,2}})",
    re.I,
)
_DESC_PLACE_COUNTY_RE = re.compile(
    rf"\b({_WORD}(?:[ \t]+{_WORD}){{0,1}})[ \t]+(county)\b",
    re.I,
)

_MUNICIPAL_TYPES = frozenset({"municipality", "city", "town", "village", "township", "borough"})

_SOCIAL_HOSTS = frozenset(
    {
        "youtube.com", "youtu.be", "facebook.com", "fb.com", "twitter.com", "x.com",
        "instagram.com", "linkedin.com", "nextdoor.com", "tiktok.com", "flickr.com",
        "spotify.com", "open.spotify.com", "anchor.fm", "vimeo.com", "google.com",
        "pinterest.com", "threads.net", "bsky.app",
    }
)

_SHARED_HOST_SUFFIXES = frozenset(
    {
        "granicus.com", "legistar.com", "civicplus.com", "municode.com",
        "civicclerk.com", "boarddocs.com", "escribe.com", "primegov.com",
        "swagit.com", "govdelivery.com", "wordpress.com", "wixsite.com",
        "squarespace.com", "weebly.com", "blogspot.com", "amazonaws.com",
        "azurewebsites.net", "github.io",
    }
)

_NON_PLACE_TRAILING = _NOT_A_PLACE | frozenset(
    {
        "meetings", "government", "govt", "channel", "official", "youtube", "news", "tv",
        "media", "updates", "live", "website", "information", "info", "page", "site",
        "we", "you", "they", "it", "where", "here", "there", "provides", "offers",
        "serves", "brings", "covers", "streams", "posts",
    }
)


@dataclass(frozen=True)
class DescriptionPlaceClaim:
    """A government place phrase found in a channel's description."""

    kind: str  # "city", "town", "village", "borough", or "county"
    place: str  # normalized token, e.g. "covington"
    state_code: str  # 2-letter uppercase code or ""
    evidence: str  # verbatim substring from description


@dataclass(frozen=True)
class JurisdictionRef:
    """Minimal jurisdiction record used for description/host matching."""

    jurisdiction_id: str
    name: str
    jurisdiction_type: str
    state_code: str
    website_url: Optional[str] = None


@dataclass(frozen=True)
class JurisdictionIndex:
    """Lookup tables over known jurisdictions for fast pure matching."""

    by_id: dict[str, JurisdictionRef]
    by_host: dict[str, tuple[JurisdictionRef, ...]]
    by_parent_host: dict[str, tuple[JurisdictionRef, ...]]
    by_name_state: dict[tuple[str, str], tuple[JurisdictionRef, ...]]


def _resolve_state_code(abbr: Optional[str], full: Optional[str]) -> str:
    if abbr:
        code = abbr.strip().upper()
        if code in STATE_NAMES:
            return code
    if full:
        return _STATE_NAME_TO_CODE.get(_norm(full), "")
    return ""


def extract_description_place_claims(description: Optional[str]) -> list[DescriptionPlaceClaim]:
    """Extract verbatim ``City/Town/County of X[, ST]`` claims from *description*."""
    text = description or ""
    if not text.strip():
        return []

    claims: list[DescriptionPlaceClaim] = []
    covered_spans: list[tuple[int, int]] = []

    def _overlaps(span: tuple[int, int]) -> bool:
        return any(not (span[1] <= s or span[0] >= e) for s, e in covered_spans)

    def _add(
        kind: str,
        raw_place: str,
        state_code: str,
        span: tuple[int, int],
        evidence: str,
        *,
        trim_trailing: bool = False,
        trim_leading: bool = False,
    ) -> None:
        ev = re.sub(r"[.,;:!?]+$", "", evidence.strip())
        rp = raw_place
        if trim_leading:
            words = rp.split()
            while len(words) > 1 and _norm(words[0]) in _NOT_A_PLACE:
                head = words.pop(0)
                ev = re.sub(rf"^{re.escape(head)}\s+", "", ev)
            rp = " ".join(words)
        if trim_trailing:
            words = rp.split()
            while len(words) > 1 and _norm(words[-1]) in _NON_PLACE_TRAILING:
                tail = words.pop()
                ev = re.sub(rf"\s+{re.escape(tail)}$", "", ev)
            rp = " ".join(words)
        place = _place(rp)
        if not place:
            return
        covered_spans.append(span)
        claims.append(
            DescriptionPlaceClaim(
                kind=kind.lower(),
                place=place,
                state_code=state_code,
                evidence=ev,
            )
        )

    for m in _DESC_CITY_OF_STATE_RE.finditer(text):
        sc = _resolve_state_code(m.group(3), m.group(4))
        if sc:
            _add(m.group(1), m.group(2), sc, m.span(), m.group(0))
    for m in _DESC_COUNTY_OF_STATE_RE.finditer(text):
        sc = _resolve_state_code(m.group(3), m.group(4))
        if sc:
            _add("county", m.group(2), sc, m.span(), m.group(0))
    for m in _DESC_PLACE_COUNTY_STATE_RE.finditer(text):
        sc = _resolve_state_code(m.group(3), m.group(4))
        if sc:
            _add("county", m.group(1), sc, m.span(), m.group(0), trim_leading=True)

    for m in _DESC_CITY_OF_RE.finditer(text):
        if not _overlaps(m.span()):
            _add(m.group(1), m.group(2), "", m.span(), m.group(0), trim_trailing=True)
    for m in _DESC_COUNTY_OF_RE.finditer(text):
        if not _overlaps(m.span()):
            _add("county", m.group(2), "", m.span(), m.group(0), trim_trailing=True)
    for m in _DESC_PLACE_COUNTY_RE.finditer(text):
        if not _overlaps(m.span()):
            _add("county", m.group(1), "", m.span(), m.group(0), trim_leading=True)

    return claims


def _norm_host(url_or_host: str) -> str:
    raw = (url_or_host or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw.lstrip("/")
    try:
        host = (urlparse(raw).hostname or "").lower()
    except ValueError:
        return ""
    return re.sub(r"^www\.", "", host)


def _parent_host(host: str) -> str:
    parts = [p for p in (host or "").split(".") if p]
    if len(parts) <= 2:
        return host
    return ".".join(parts[-2:])


def _is_shared_or_portal_host(host: str) -> bool:
    if not host:
        return True
    parent = _parent_host(host)
    if parent in _SHARED_HOST_SUFFIXES:
        return True
    parts = host.split(".")
    if len(parts) == 2 and parts[1] == "gov" and parts[0].upper() in STATE_NAMES:
        return True
    return False


def _is_social_host(host: str) -> bool:
    if not host:
        return True
    parent = _parent_host(host)
    return host in _SOCIAL_HOSTS or parent in _SOCIAL_HOSTS


def build_jurisdiction_index(jurisdictions: Iterable[JurisdictionRef]) -> JurisdictionIndex:
    """Build in-memory lookup tables for website host and place+state matching."""
    by_id: dict[str, JurisdictionRef] = {}
    by_host: dict[str, list[JurisdictionRef]] = {}
    by_parent_host: dict[str, list[JurisdictionRef]] = {}
    by_name_state: dict[tuple[str, str], list[JurisdictionRef]] = {}

    for j in jurisdictions:
        by_id[j.jurisdiction_id] = j
        token = _target_token(j.name)
        state = (j.state_code or "").strip().upper()
        if token and state:
            by_name_state.setdefault((token, state), []).append(j)
        if j.website_url:
            host = _norm_host(j.website_url)
            if host and not _is_social_host(host):
                by_host.setdefault(host, []).append(j)
                if not _is_shared_or_portal_host(host):
                    by_parent_host.setdefault(_parent_host(host), []).append(j)

    return JurisdictionIndex(
        by_id=by_id,
        by_host={k: tuple(v) for k, v in by_host.items()},
        by_parent_host={k: tuple(v) for k, v in by_parent_host.items()},
        by_name_state={k: tuple(v) for k, v in by_name_state.items()},
    )


def _extract_channel_link_items(
    external_links: Optional[Sequence[Any]],
    description: Optional[str],
) -> list[tuple[str, str]]:
    """Return unique ``(norm_host, verbatim_evidence)`` pairs from links & description."""
    out: list[tuple[str, str]] = []
    seen_hosts: set[str] = set()

    def _add(raw_url: str) -> None:
        u = re.sub(r"""[),.;:'">\]}]+$""", "", (raw_url or "").strip())
        if not u:
            return
        host = _norm_host(u)
        if not host or "." not in host or _is_social_host(host) or host in seen_hosts:
            return
        seen_hosts.add(host)
        out.append((host, u))

    for item in external_links or ():
        if isinstance(item, Mapping):
            url = item.get("url") or ""
        elif isinstance(item, str):
            url = item
        else:
            url = ""
        if url:
            _add(str(url))

    desc = description or ""
    if desc:
        for m in re.finditer(r"https?://[^\s<>()\[\]\"']+", desc, re.I):
            _add(m.group(0))
        for m in re.finditer(r"(?<![@\w/])www\.[^\s<>()\[\]\"']+", desc, re.I):
            _add(m.group(0))
        for m in re.finditer(r"(?<![@\w/.-])([a-z0-9-]+(?:\.[a-z0-9-]+)*\.gov)\b", desc, re.I):
            _add(m.group(1))

    return out


def _parse_gov_host_hint(host: str) -> tuple[str, str, str]:
    """
    Parse a ``.gov`` host into ``(kind_hint, slug_letters, state_code_hint)``.

    For example ``covingtonwa.gov`` -> ``("", "covington", "WA")``;
    ``cityofbartow.gov`` -> ``("city", "bartow", "")``.
    """
    if not host or not host.endswith(".gov"):
        return "", "", ""
    parts = host.split(".")
    if len(parts) < 2:
        return "", "", ""
    label = re.sub(r"[^a-z]", "", parts[-2].lower())
    if not label:
        return "", "", ""

    kind = ""
    for prefix, k in (("cityof", "city"), ("townof", "town"), ("villageof", "village"), ("countyof", "county")):
        if label.startswith(prefix) and len(label) > len(prefix) + 2:
            kind = k
            label = label[len(prefix):]
            break

    state_hint = ""
    if len(label) > 4:
        tail = label[-2:].upper()
        if tail in STATE_NAMES:
            state_hint = tail
            label = label[:-2]

    if not kind and label.endswith("county") and len(label) > 6:
        kind = "county"
        label = label[:-6]

    return kind, label, state_hint


def _claim_matches_jurisdiction(claim: DescriptionPlaceClaim, jtype: str, jname: str, state_code: str) -> bool:
    jt = (jtype or "").strip().lower()
    if claim.state_code and state_code and claim.state_code != state_code.upper():
        return False
    target = _target_token(jname)
    if not target or (claim.place != target and not claim.place.endswith(" " + target)):
        return False
    if claim.kind == "county":
        return jt == "county"
    return jt in _MUNICIPAL_TYPES


def _filter_claims_by_type(
    candidates: Sequence[JurisdictionRef],
    kind: str,
) -> list[JurisdictionRef]:
    if kind == "county":
        return [j for j in candidates if (j.jurisdiction_type or "").lower() == "county"]
    muni = [j for j in candidates if (j.jurisdiction_type or "").lower() in _MUNICIPAL_TYPES]
    if kind in ("city", "town") and len(muni) > 1:
        exact_type = [j for j in muni if (j.jurisdiction_type or "").lower() == kind]
        if exact_type:
            return exact_type
    return muni


def match_host_to_jurisdictions(host: str, index: JurisdictionIndex) -> list[JurisdictionRef]:
    """Match a channel link host against known jurisdiction ``website_url`` hosts or ``.gov`` names."""
    if not host:
        return []
    exact = index.by_host.get(host)
    if exact:
        return list(exact)
    if not _is_shared_or_portal_host(host):
        parent_hits = index.by_parent_host.get(_parent_host(host))
        if parent_hits:
            return list(parent_hits)
    if host.endswith(".gov"):
        kind, slug, state_hint = _parse_gov_host_hint(host)
        if slug and state_hint:
            hits = [
                j
                for (tok, st), refs in index.by_name_state.items()
                if st == state_hint and tok.replace(" ", "") == slug
                for j in refs
            ]
            if kind:
                hits = _filter_claims_by_type(hits, kind)
            return hits
    return []


def _gov_host_verdict(
    host: str,
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
) -> Optional[str]:
    kind, slug, state_hint = _parse_gov_host_hint(host)
    if not slug:
        return None
    target_slug = _target_token(jurisdiction_name).replace(" ", "")
    jtype = (jurisdiction_type or "").strip().lower()
    state = (state_code or "").strip().upper()

    if state_hint and state and state_hint != state and STATE_NAMES[state_hint].replace(" ", "") not in target_slug:
        return "disagrees"
    if kind == "county" and jtype in _MUNICIPAL_TYPES:
        return "disagrees"
    if kind in ("city", "town", "village") and jtype == "county":
        return "disagrees"
    if target_slug and slug != target_slug:
        return "disagrees"
    if target_slug and slug == target_slug and (not state_hint or state_hint == state):
        return "agrees"
    return None


# Words just before a description place phrase that say the channel *belongs* to that
# government (#1914): "channel for the City of Chino, CA", "official YouTube Channel
# of Orange County, Virginia". Without one ("Chatham is a village in Sangamon County,
# Illinois") the phrase only says where a place is and cannot contradict the filing.
_OWNER_RE = re.compile(
    r"\b(?:city|town|village|borough|township|county|parish)\s+of\b|\bchannel\s+(?:for|of)\b|\bofficial\b"
    r"|\bgovernment\s+of\b|\bmedia\s+from\b|\bmeetings\s+of\b|\bnews\s+from\b|\bproduced\s+by\b"
    r"|\baccount\s+for\b|\bpage\s+for\b|\bvideos\s+from\b|\bcovering\b|\bused\s+by\b",
    re.I,
)


_LOCATED_RE = re.compile(
    r"\b(?:located|situated|lies|nestled|in\s+the\s+heart\s+of|is\s+a\s+(?:city|town|village|borough|community)\b)",
    re.I,
)


def _is_ownership_claim(description: Optional[str], evidence: str) -> bool:
    """True when *evidence* reads as the channel's owner, not a location mention.

    Looks at the evidence itself and at most 40 characters before it, within the same
    sentence (#1914).
    """
    text = description or ""
    at = text.find(evidence)
    if at < 0:
        return bool(_OWNER_RE.search(evidence))
    before = text[max(0, at - 40) : at]
    before = re.split(r"[.!?\n]", before)[-1]
    if _LOCATED_RE.search(before + evidence):
        return False  # "The City of Fargo is located in Cass County, North Dakota"
    return bool(_OWNER_RE.search(before + evidence))


def _is_state_government_host(host: str) -> bool:
    """'oregon.gov', 'www.ny.gov', 'dot.texas.gov': a state's own site."""
    parts = (host or "").lower().removeprefix("www.").split(".")
    if len(parts) < 2 or parts[-1] != "gov":
        return False
    label = parts[-2]
    portals = {n.replace(" ", "") for n in STATE_NAMES.values()} | {"mass", "penn", "ohio"}
    return label in portals or label.upper() in STATE_NAMES


def _host_names_filed_place(host: str, jurisdiction_name: str, state_code: str) -> bool:
    """'boston.gov' names Boston MA; 'pasadenatx.gov' does not name Pasadena CA (#1914)."""
    compact = re.sub(r"[^a-z]", "", _target_token(jurisdiction_name or ""))
    if len(compact) < 4:
        return False
    label = re.sub(r"[^a-z]", "", (host or "").split(".")[0].lower())
    if compact not in label:
        return False
    rest = label.replace(compact, "", 1)
    for affix in ("cityof", "townof", "villageof", "countyof", "boroughof", "county", "city", "town", "village", "co"):
        rest = rest.removeprefix(affix).removesuffix(affix)
    other_state = len(rest) == 2 and rest.upper() in STATE_NAMES and rest.upper() != (state_code or "").upper()
    return not other_state


def evaluate_channel_says(
    *,
    filed_jurisdiction_id: str,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
    channel_description: Optional[str] = None,
    channel_external_links: Optional[Sequence[Any]] = None,
    jurisdiction_index: Optional[JurisdictionIndex] = None,
) -> dict[str, Optional[str]]:
    """
    Compare a channel's own description and website links against the filed jurisdiction.

    Returns a dict with ``channel_says`` (``"agrees"`` | ``"disagrees"`` | ``"silent"``),
    ``channel_says_jurisdiction_id`` (set only when pointing to a single jurisdiction),
    and ``channel_says_evidence`` (verbatim quote from description or link URL).
    """
    agrees_evidence: list[str] = []
    disagrees_evidence: list[str] = []
    suggested_ids: set[str] = set()

    filed_ref = jurisdiction_index.by_id.get(filed_jurisdiction_id) if jurisdiction_index else None
    filed_host = _norm_host(filed_ref.website_url or "") if filed_ref and filed_ref.website_url else ""

    # 1. Website host signals (external links + URLs/.gov hosts in description)
    for host, raw_evidence in _extract_channel_link_items(channel_external_links, channel_description):
        if _is_state_government_host(host):
            continue  # oregon.gov/ODOT names a state agency, not a town (#1914)
        if _host_names_filed_place(host, jurisdiction_name, state_code):
            agrees_evidence.append(raw_evidence)
            continue
        if filed_host and (
            host == filed_host
            or (not _is_shared_or_portal_host(host) and _parent_host(host) == _parent_host(filed_host))
        ):
            agrees_evidence.append(raw_evidence)
            suggested_ids.add(filed_jurisdiction_id)
            continue

        if jurisdiction_index is not None:
            hits = match_host_to_jurisdictions(host, jurisdiction_index)
            if hits:
                for h in hits:
                    suggested_ids.add(h.jurisdiction_id)
                if any(h.jurisdiction_id == filed_jurisdiction_id for h in hits):
                    agrees_evidence.append(raw_evidence)
                else:
                    disagrees_evidence.append(raw_evidence)
                continue

        if host.endswith(".gov"):
            verdict = _gov_host_verdict(
                host,
                jurisdiction_name=jurisdiction_name,
                jurisdiction_type=jurisdiction_type,
                state_code=state_code,
            )
            if verdict == "agrees":
                agrees_evidence.append(raw_evidence)
            elif verdict == "disagrees":
                disagrees_evidence.append(raw_evidence)

    # 2. Description place-phrase signals ("City/Town/County of X, ST")
    for claim in extract_description_place_claims(channel_description):
        if _claim_matches_jurisdiction(claim, jurisdiction_type, jurisdiction_name, state_code):
            agrees_evidence.append(claim.evidence)
            if claim.state_code:
                suggested_ids.add(filed_jurisdiction_id)
        elif not _is_ownership_claim(channel_description, claim.evidence):
            continue  # a location mention, not a claim of ownership (#1914)
        else:
            disagrees_evidence.append(claim.evidence)
            if jurisdiction_index is not None and claim.state_code:
                # "channel of orange" -> try "of orange", then "orange" (#1914).
                words = claim.place.split()
                hits = ()
                for start in range(len(words)):
                    named = jurisdiction_index.by_name_state.get((" ".join(words[start:]), claim.state_code), ())
                    if named:
                        # Stop at the longest name that exists ("new milford" never
                        # falls back to "milford").
                        hits = _filter_claims_by_type(named, claim.kind)
                        break
                for h in hits:
                    suggested_ids.add(h.jurisdiction_id)

    if disagrees_evidence:
        channel_says = "disagrees"
        evidence_list = disagrees_evidence
    elif agrees_evidence:
        channel_says = "agrees"
        evidence_list = agrees_evidence
    else:
        channel_says = "silent"
        evidence_list = []

    deduped_evidence = list(dict.fromkeys(evidence_list))
    return {
        "channel_says": channel_says,
        "channel_says_jurisdiction_id": next(iter(suggested_ids)) if len(suggested_ids) == 1 else None,
        "channel_says_evidence": "; ".join(deduped_evidence[:2]) if deduped_evidence else None,
    }


def _names_another_place(says: dict, name: str, state: str, index: JurisdictionIndex) -> bool:
    """A channel-only hit (#1914) needs a resolved suggestion that is a *different*
    place: another name or another state. Free-text claims without a state ("City of
    Clay is not") and same-place duplicate ids are not reported."""
    if says.get("channel_says") != "disagrees":
        return False
    ref = index.by_id.get(says.get("channel_says_jurisdiction_id") or "")
    if ref is None:
        return False
    same_name = _target_token(ref.name) == _target_token(name or "")
    return not (same_name and (ref.state_code or "").upper() == (state or "").upper())


def scan(
    dsn: str,
    *,
    min_videos: int,
    min_named: int,
    min_share: float,
    channel_disagrees: bool = False,
) -> list[dict]:
    """Read-only: channels whose video titles consistently name another government.

    With ``channel_disagrees`` (#1914) also channels whose titles look fine but whose
    own description or website names another government (``flagged_by: channel_says``).
    """
    import psycopg2

    out: list[dict] = []
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(_JURISDICTION_INDEX_SQL)
        j_index = build_jurisdiction_index(
            JurisdictionRef(
                jurisdiction_id=jid,
                name=jname,
                jurisdiction_type=jtype or "",
                state_code=st or "",
                website_url=wurl,
            )
            for jid, jname, jtype, st, wurl in cur.fetchall()
        )
        cur.execute(_SCAN_SQL, (min_videos,))
        for channel_id, jid, name, jtype, state, titles, ch_desc, ch_links in cur.fetchall():
            hit = channel_videos_name_other_government(
                titles,
                jurisdiction_name=name,
                jurisdiction_type=jtype,
                state_code=state,
                min_named=min_named,
                min_share=min_share,
            )
            says = evaluate_channel_says(
                filed_jurisdiction_id=jid,
                jurisdiction_name=name,
                jurisdiction_type=jtype,
                state_code=state,
                channel_description=ch_desc,
                channel_external_links=ch_links,
                jurisdiction_index=j_index,
            )
            if not hit and not (channel_disagrees and _names_another_place(says, name, state, j_index)):
                continue
            n_titles, n_named, n_other = hit or (len(titles), 0, 0)
            examples = [
                t for t in titles
                if title_names_other_government(
                    t, jurisdiction_name=name, jurisdiction_type=jtype, state_code=state
                )
            ][:3]
            out.append(
                {
                    "channel_id": channel_id,
                    "jurisdiction_id": jid,
                    "jurisdiction_name": name,
                    "state_code": state,
                    "videos": n_titles,
                    "titles_naming_a_government": n_named,
                    "titles_naming_another": n_other,
                    "examples": examples,
                    "flagged_by": "titles" if hit else "channel_says",
                    **says,
                }
            )
    out.sort(key=lambda r: (-r["titles_naming_another"], r["channel_id"]))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    import json
    import os

    from dotenv import load_dotenv
    from loguru import logger

    load_dotenv()

    parser = argparse.ArgumentParser(description="Read-only scan for channels filed under the wrong government.")
    parser.add_argument("--min-videos", type=int, default=5)
    parser.add_argument("--min-named", type=int, default=3)
    parser.add_argument("--min-share", type=float, default=0.6)
    parser.add_argument("--json", action="store_true", help="Print every hit as JSON lines")
    parser.add_argument(
        "--channel-disagrees",
        action="store_true",
        help="Also list channels whose own description/website names another government (#1914)",
    )
    args = parser.parse_args(argv)

    dsn = (
        os.environ.get("DATABASE_URL")
        or os.environ.get("NEON_DATABASE_URL_DEV")
        or os.environ.get("NEON_DATABASE_URL")
        or "host={h} port={p} dbname=open_navigator user={u} password={pw}".format(
            h=os.environ.get("POSTGRES_HOST", "localhost"),
            p=os.environ.get("POSTGRES_PORT", "5433"),
            u=os.environ.get("POSTGRES_USER", "postgres"),
            pw=os.environ.get("POSTGRES_PASSWORD", ""),
        )
    )
    hits = scan(
        dsn,
        min_videos=args.min_videos,
        min_named=args.min_named,
        min_share=args.min_share,
        channel_disagrees=args.channel_disagrees,
    )
    for h in hits:
        if args.json:
            print(json.dumps(h))
        else:
            logger.info(
                "{channel_id} filed under {jurisdiction_id} ({jurisdiction_name}, {state_code}): "
                "{titles_naming_another}/{titles_naming_a_government} government-naming titles name another; "
                "channel_says={channel_says} ({channel_says_jurisdiction_id}); e.g. {ex}",
                ex=h["examples"][:1],
                **{k: v for k, v in h.items() if k != "examples"},
            )
    logger.success("{} channel/jurisdiction pairs flagged", len(hits))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
