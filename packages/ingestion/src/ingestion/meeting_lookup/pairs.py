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


# #3463: a meeting Google can point to a recording of is one we can read. The link is the recording, not a news story.
# #3510 (owner, 2026-12-13): a video on the government's own Facebook page is an official recording too.
RECORDING_RULE = (
    "Only meetings with a public video recording; the link is the recording (YouTube, Granicus, CivicClerk, Legistar, "
    "Swagit, the government's own video page, or a video on the government's own Facebook page), not news or a "
    "resident's, campaign or advocacy post."
)


def question_text(verb_phrase: str) -> str:
    return f"whether to {verb_phrase.strip()}"


# How many meetings each question asks for (owner, 2026-12-13, #3467: top 10, not top 5).
TOP_N = 10
# A pasted answer counts toward the current round only when its prompt asked for TOP_N meetings with a recording
# link (#3463, #3467); answers to older prompts stay stored and matched, but their topics are asked again.
ROUND_MARKS = (f"top {TOP_N} ", f"up to {TOP_N} ")


def is_current_round(prompt: str) -> bool:
    p = prompt.lower()
    return "recording link" in p and any(m in p for m in ROUND_MARKS)


def build_prompt(state_code: str, question: str) -> str:
    """One question (the #3422 per-question form, kept for answers already stored)."""
    state = STATE_NAMES[state_code.upper()]
    return (
        f"Top {TOP_N} local government meetings in 2026 in {state} where residents argued {question}. "
        f"{RECORDING_RULE} "
        f"Answer ONLY as {TOP_N} lines: place | body | date (YYYY-MM-DD) | recording link. No other text."
    )


def build_topic_prompt(state_code: str, questions: list[str]) -> str:
    """One topic: short on purpose, the owner pastes from a phone. Lines only, each led by its Q number."""
    state = STATE_NAMES[state_code.upper()]
    numbered = " ".join(f"Q{i}: {q}." for i, q in enumerate(questions, start=1))
    return (
        f"For each question below, the top {TOP_N} local government meetings in 2026 in {state} where residents argued it. "
        f"{RECORDING_RULE} "
        "Answer ONLY as lines: Q<n> | place | body | date (YYYY-MM-DD) | recording link. No other text. "
        f"{numbered}"
    )


# The local bodies a state has, where they are not counties (#3440): Alaska's boroughs, Louisiana's parishes.
_SUPERVISORS = "city council or county board of supervisors"
_COUNTY_COUNCIL = "city council or county council"
_SELECT_BOARD = "city council or select board"
# What a state calls its local bodies, so Google is asked for the meetings that state actually holds (#3440, #3446).
LOCAL_BODIES = {
    "AK": "city council or borough assembly",
    "LA": "city council or parish council",
    "AZ": _SUPERVISORS,
    "CA": _SUPERVISORS,
    "IA": _SUPERVISORS,
    "MS": _SUPERVISORS,
    "VA": _SUPERVISORS,
    "WI": _SUPERVISORS,
    "AR": "city council or county quorum court",
    "KY": "city council or county fiscal court",
    "TX": "city council or county commissioners court",
    "NY": "city council or county legislature",
    "IL": "city council or county board",
    "SC": _COUNTY_COUNCIL,
    "DE": _COUNTY_COUNCIL,
    "HI": "county council",  # Hawaii has no city governments; its four counties are the local governments
    # no county government: cities and towns
    "CT": "city council or town council",
    "RI": "city council or town council",
    "MA": _SELECT_BOARD,
    "VT": _SELECT_BOARD,
    "NH": _SELECT_BOARD,
    "ME": _SELECT_BOARD,
}


def local_bodies(state_code: str) -> str:
    return LOCAL_BODIES.get(state_code.upper(), "city council or county commission")


def build_fallback_prompt(state_code: str, question: str, q: int = 1) -> str:
    """One short, looser prompt for one question, for a topic link Google returned nothing for (#3429)."""
    state = STATE_NAMES[state_code.upper()]
    return (
        f"Up to {TOP_N} {state} {local_bodies(state_code)} meetings in 2026 that debated {question}. "
        f"{RECORDING_RULE} "
        f"One per line: Q{q} | place | body | date (YYYY-MM-DD) | recording link"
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


@dataclass(frozen=True)
class TopicUnit:
    """One Google link: a state and a topic, with the topic's questions numbered Q1..Qn in order."""

    state_code: str
    topic: str
    questions: tuple[tuple[str, str], ...]  # (slug, question text)

    @property
    def key(self) -> tuple[str, str]:
        return (self.state_code, f"topic:{self.topic}")

    @property
    def empty_key(self) -> tuple[str, str]:
        """Recorded when Google returned nothing for the topic link (#3429); the questions go one by one instead."""
        return (self.state_code, f"empty:topic:{self.topic}")


def topic_units(
    subquestions: list[tuple[str, str, str]], states: list[str] | None = None
) -> list[TopicUnit]:
    """Every topic for every state (Alabama first, then by state name), its questions in list order."""
    by_topic: dict[str, list[tuple[str, str]]] = {}
    for topic, slug, verb in subquestions:
        by_topic.setdefault(topic, []).append((slug, question_text(verb)))
    codes = states or sorted(STATE_NAMES, key=lambda c: (c != "AL", STATE_NAMES[c]))
    return [TopicUnit(c, t, tuple(qs)) for c in codes for t, qs in by_topic.items()]


def tier1_units(states: list[str] | None = None) -> list[TopicUnit]:
    from llm.gemini.audio_extract import tier1_subquestions

    return topic_units(tier1_subquestions(), states)


def unit_answered(unit: TopicUnit, answered: set[tuple[str, str]]) -> bool:
    """A topic answer covers all its questions; so do per-question answers (#3422) that cover every one of them."""
    return unit.key in answered or all(
        (unit.state_code, slug) in answered for slug, _ in unit.questions
    )


def next_units(
    units: list[TopicUnit], answered: set[tuple[str, str]], count: int
) -> list[TopicUnit]:
    """The first ``count`` units not yet answered."""
    return [u for u in units if not unit_answered(u, answered)][:count]
