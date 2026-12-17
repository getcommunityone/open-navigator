"""The places a saved directory page's links name (#2767), shown after a person saves the page.

A Python mirror of the match in ``dbt_project/models/intermediate/int_state_directory_jurisdiction_url.sql``, for one
page at the moment it is saved, so the person sees right away whether the page was worth saving. The warehouse match
stays the authority: it runs on the next load of ``ingestion.state_directories.links`` and dbt build.

Rules, as the dbt model:

- only off-site links (``page_rows``), with anchor text of 3 to 60 characters, no social media and no document files;
- the anchor's normalized name (``names.normalize_name``) equals a city, town or county's in the page's state, and the
  anchor's kind hint (county, city, township) agrees with the jurisdiction's type;
- a link is kept only when it is unambiguous: exactly one city or county candidate, or with none, exactly one
  candidate.

The portal-host rule (a host linked for more than five places) needs the whole state, so it isn't applied here, and
neither is the GNIS-id match (a saved page carries no source GNIS id).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from ingestion.state_directories.links import page_rows
from ingestion.state_directories.names import normalize_name

_SOCIAL = re.compile(
    r"(^|\.)(facebook|twitter|x|instagram|youtube|youtu|linkedin|tiktok|pinterest|nextdoor|flickr|google|bit)\.(com|be|ly)$"
)
_DOCUMENT = re.compile(r"\.(pdf|docx?|xlsx?|jpe?g|png|gif|zip)(\?|$)", re.IGNORECASE)
#: jurisdictions mart types: a city or county is preferred over a town of the same name, as in the dbt model.
PREFERRED = ("city", "county")
_KIND_OK = {"county": {"county"}, "city": {"city", "town"}, "township": {"town"}}


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    name: str
    jurisdiction_type: str


@dataclass(frozen=True)
class MatchedPlace:
    jurisdiction_id: str
    name: str
    link_url: str


_JUR_PREFIX = re.compile(
    r"^(city|town|village|county|borough|township|municipality|parish) of "
)
_JUR_SUFFIX = re.compile(r" (county|parish|borough|city|town|village|municipality)$")


def _key(name: str) -> str:
    """A jurisdiction's name key, as the dbt model's ``jur`` CTE builds it. Unlike an anchor's key, a trailing
    "township" stays, so "Afton Township" keys as ``aftontownship`` there too."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", re.sub(r"[.']", "", name.lower()))
    return _JUR_SUFFIX.sub("", _JUR_PREFIX.sub("", cleaned.strip())).replace(" ", "")


def match_places(
    html: str, page_url: str, state_code: str, places: Iterable[Place]
) -> list[MatchedPlace]:
    """The places the page's links name without doubt, one per place (its first link), sorted by name."""
    by_key: dict[str, list[Place]] = {}
    for p in places:
        if p.jurisdiction_type in ("city", "town", "county"):
            by_key.setdefault(_key(p.name), []).append(p)
    found: dict[str, MatchedPlace] = {}
    for row in page_rows(state_code, page_url, html, datetime.now(UTC)):
        anchor = (row.get("anchor_text") or "").strip()
        url = row["link_url"]
        if (
            not 3 <= len(anchor) <= 60
            or _SOCIAL.search(row.get("link_host") or "")
            or _DOCUMENT.search(url)
        ):
            continue
        key, hint = normalize_name(anchor)
        if len(key) < 3:
            continue
        cands = [
            p
            for p in by_key.get(key, [])
            if hint is None or p.jurisdiction_type in _KIND_OK[hint]
        ]
        preferred = [p for p in cands if p.jurisdiction_type in PREFERRED]
        pick = (
            preferred[0]
            if len(preferred) == 1
            else (cands[0] if not preferred and len(cands) == 1 else None)
        )
        if pick and pick.jurisdiction_id not in found:
            found[pick.jurisdiction_id] = MatchedPlace(
                pick.jurisdiction_id, pick.name, url
            )
    return sorted(found.values(), key=lambda m: (m.name.lower(), m.jurisdiction_id))
