"""Build the prompt batches for the Google lookup (#2766)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

PROMPT_HEADER = (
    "Find each local government's official website (its own site, not chamber, tourism, school, news, "
    "Wikipedia or directory). Reply only with CSV lines id,website . Copy each id exactly; leave website "
    "empty if not sure; do not guess.\n"
)
GOOGLE_URL = "https://www.google.com/search?udm=50&q="
MAX_ENCODED_CHARS = 1900
TYPE_ORDER = {"county": 0, "city": 1, "town": 2}

# Counties first, then cities by population desc, then towns by population desc.
SELECT_MISSING_SQL = """
SELECT jurisdiction_id, name, jurisdiction_type, state_code, population
FROM public.jurisdictions
WHERE is_government AND website_url IS NULL
  AND jurisdiction_type IN ('county', 'city', 'town')
ORDER BY CASE jurisdiction_type WHEN 'county' THEN 0 WHEN 'city' THEN 1 ELSE 2 END,
         population DESC NULLS LAST, jurisdiction_id
"""


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    name: str
    jurisdiction_type: str
    state_code: str


def fix_mojibake(s: str) -> str:
    """Repair UTF-8 text that was decoded as latin-1 ('Ã±' -> 'ñ'); leave anything else alone."""
    if "Ã" in s or "Â" in s:
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def place_line(p: Place) -> str:
    suffix = " town/township" if p.jurisdiction_type == "town" else ""
    return f"{p.jurisdiction_id},{fix_mojibake(p.name or '')}{suffix}, {p.state_code}"


def build_prompt(places: list[Place]) -> str:
    return PROMPT_HEADER + "\n".join(place_line(p) for p in places)


def google_url(prompt: str) -> str:
    return GOOGLE_URL + quote_plus(prompt)


def sort_places(
    places: list[Place], population: dict[str, int | None] | None = None
) -> list[Place]:
    """Order helper for tests/in-memory use: type rank, then population desc (missing last)."""
    pop = population or {}
    return sorted(
        places,
        key=lambda p: (
            TYPE_ORDER.get(p.jurisdiction_type, 9),
            -(pop.get(p.jurisdiction_id) or 0),
        ),
    )


def make_batches(
    places: list[Place], max_encoded: int = MAX_ENCODED_CHARS
) -> list[list[Place]]:
    """Greedily grow each batch while the encoded prompt stays within ``max_encoded`` characters."""
    batches: list[list[Place]] = []
    current: list[Place] = []
    for p in places:
        trial = current + [p]
        if current and len(quote_plus(build_prompt(trial))) > max_encoded:
            batches.append(current)
            current = [p]
        else:
            current = trial
    if current:
        batches.append(current)
    return batches
