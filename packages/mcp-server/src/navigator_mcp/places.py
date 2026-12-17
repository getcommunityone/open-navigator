"""Places: our jurisdiction_id first, and Open Publica's government_id understood.

CommunityOne Navigator identifies a place by ``jurisdiction_id`` (``<name-slug>_<Census GEOID>``, e.g. ``tuscaloosa_0177256``),
so the GEOID ties it to the Census standard. Every tool that takes a ``government_id`` (Open Publica's argument name)
accepts any of:

- our ``jurisdiction_id`` (``tuscaloosa_0177256``);
- a bare Census GEOID (``0177256`` for a place, ``01125`` for a county);
- an Open Publica ``government_id`` (``tuscaloosa-alabama``, ``sacramento_county-california``): the name before the
  last ``-`` (``_`` = space) and the full state name after it, resolved through our jurisdiction search.

``/api/jurisdictions/{id}/bodies`` takes a jurisdiction_id or a GEOID and answers with the canonical jurisdiction_id,
name and state, so it is the resolver.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

from navigator_mcp.api import NavigatorAPI

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky",
    "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
STATE_CODE_BY_NAME = {v.lower(): k for k, v in STATES.items()}

_JURISDICTION_ID_RE = re.compile(r"^[a-z0-9_]+_(\d{5}|\d{7})$")
_GEOID_RE = re.compile(r"^(\d{5}|\d{7})$")
_OPENPUBLICA_ID_RE = re.compile(r"^([a-z0-9_.']+)-([a-z_]+)$")


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    name: str
    state_code: str | None
    state: str | None
    bodies: tuple[dict[str, Any], ...] = field(default=(), compare=False)

    @property
    def geoid(self) -> str | None:
        m = re.search(r"_(\d{5}|\d{7})$", self.jurisdiction_id)
        return m.group(1) if m else None

    @property
    def is_county(self) -> bool:
        return bool(self.geoid and len(self.geoid) == 5)

    @property
    def openpublica_government_id(self) -> str | None:
        """The id Open Publica would give this place (``tuscaloosa-alabama``); derived, not looked up."""
        return openpublica_id(self.name, self.state)

    @property
    def display_name(self) -> str:
        return f"{self.name}, {self.state}" if self.state else self.name


def openpublica_id(name: str | None, state: str | None) -> str | None:
    if not name or not state:
        return None
    slug = lambda s: re.sub(r"\s+", "_", re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).strip())
    return f"{slug(name)}-{slug(state)}"


def parse_openpublica_id(value: str) -> tuple[str, str] | None:
    """``sacramento_county-california`` -> ("sacramento county", "california"); None if it isn't that form."""
    m = _OPENPUBLICA_ID_RE.match(value.strip().lower())
    if not m:
        return None
    name, state = m.group(1).replace("_", " "), m.group(2).replace("_", " ")
    return (name, state) if state in STATE_CODE_BY_NAME else None


class PlaceResolver:
    """Resolve any accepted id to a Place. Answers are cached for an hour, at most CACHE_SIZE of them, so a public
    server neither grows without bound nor serves body lists that are days old."""

    CACHE_SIZE = 2048
    CACHE_SECONDS = 3600

    def __init__(self, api: NavigatorAPI) -> None:
        self.api = api
        self._cache: dict[str, tuple[float, Place | None]] = {}

    def resolve(self, government_id: str) -> Place | None:
        key = (government_id or "").strip()
        if not key or len(key) > 120:
            return None
        now = time.monotonic()
        hit = self._cache.get(key)
        if hit and now - hit[0] < self.CACHE_SECONDS:
            return hit[1]
        place = self._resolve(key)
        if len(self._cache) >= self.CACHE_SIZE:
            self._cache.clear()
        self._cache[key] = (now, place)
        return place

    def _resolve(self, key: str) -> Place | None:
        low = key.lower()
        if _JURISDICTION_ID_RE.match(low) or _GEOID_RE.match(low):
            return self.by_canonical_id(low)
        parsed = parse_openpublica_id(low)
        if parsed:
            name, state = parsed
            geoid = self.geoid_by_name(name, STATE_CODE_BY_NAME[state])
            return self.by_canonical_id(geoid) if geoid else None
        return None

    def by_canonical_id(self, jurisdiction_id_or_geoid: str) -> Place | None:
        body = self.api.get_json(f"/api/jurisdictions/{jurisdiction_id_or_geoid}/bodies")
        if not body or not body.get("jurisdiction_id"):
            return None
        return Place(
            jurisdiction_id=body["jurisdiction_id"],
            name=body.get("jurisdiction_name") or body["jurisdiction_id"],
            state_code=body.get("state_code"),
            state=body.get("state") or STATES.get(body.get("state_code") or ""),
            bodies=tuple(body.get("bodies") or ()),
        )

    def geoid_by_name(self, name: str, state_code: str) -> str | None:
        """The GEOID of the jurisdiction named ``name`` in ``state_code``: an exact title match wins."""
        hits = self.search_jurisdictions(name, state_code=state_code, limit=10)
        want = name.strip().lower()
        # Exact title only: the top fuzzy hit for "Springfield" can be another place, and a wrong government is
        # worse than none.
        exact = [h for h in hits if (h.get("title") or "").strip().lower() == want]
        return ((exact[0] if exact else {}).get("metadata") or {}).get("geoid")

    def search_jurisdictions(self, query: str, state_code: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        body = self.api.get_json(
            "/api/search", {"q": query, "types": "jurisdictions", "state": state_code, "limit": min(limit, 50)}
        ) or {}
        hits = ((body.get("results") or {}).get("jurisdictions")) or []
        if state_code:
            hits = [h for h in hits if ((h.get("metadata") or {}).get("state_code") or state_code) == state_code]
        return hits
