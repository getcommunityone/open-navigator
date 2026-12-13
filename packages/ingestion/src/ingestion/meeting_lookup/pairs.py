"""The (state, question) pairs to search, and the Google AI Mode prompt and link for each (#3422)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

#: Same base as the website lookup (``ingestion.website_lookup.batches.GOOGLE_URL``).
GOOGLE_URL = "https://www.google.com/search?udm=50&q="

STATE_NAMES: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}


@dataclass(frozen=True)
class Pair:
    state_code: str
    slug: str
    topic: str
    question: (
        str  # plain words, e.g. "whether to approve the named data center project"
    )


def question_text(verb_phrase: str) -> str:
    return f"whether to {verb_phrase.strip()}"


def build_prompt(state_code: str, question: str) -> str:
    """Short on purpose: the owner pastes from a phone. Five fixed-format lines, nothing else."""
    state = STATE_NAMES[state_code.upper()]
    return (
        f"Top 5 local government meetings in 2026 in {state} where residents argued {question}. "
        "Answer ONLY as 5 lines: place | body | date (YYYY-MM-DD) | link. No other text."
    )


def google_url(prompt: str) -> str:
    return GOOGLE_URL + quote_plus(prompt)


def all_pairs(
    subquestions: list[tuple[str, str, str]], states: list[str] | None = None
) -> list[Pair]:
    """Every active Tier 1 question for every state: Alabama first, then by state name."""
    codes = states or sorted(STATE_NAMES, key=lambda c: (c != "AL", STATE_NAMES[c]))
    return [
        Pair(c, slug, topic, question_text(verb))
        for c in codes
        for topic, slug, verb in subquestions
    ]


def tier1_pairs(states: list[str] | None = None) -> list[Pair]:
    from llm.gemini.audio_extract import tier1_subquestions

    return all_pairs(tier1_subquestions(), states)


def next_pairs(
    pairs: list[Pair], answered: set[tuple[str, str]], count: int
) -> list[Pair]:
    """The first ``count`` pairs not yet answered."""
    return [p for p in pairs if (p.state_code, p.slug) not in answered][:count]
