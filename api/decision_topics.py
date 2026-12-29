"""
The short list of topics a decision is shown under (#5566).

``event_decision.primary_theme`` is free text from our AI reading: about 370 wordings for the same dozen subjects
("Zoning and Land Use", "Land Use & Zoning", "Planning and Zoning"). This table groups them with plain keyword rules, read
in order: the first rule that fits gives the topic. A theme that fits none has no topic, and nothing is guessed for it.

This is the one place the list lives. The label on a card (``lead_decision.topic_label``), the ``topic`` filter of
``GET /api/meetings`` and the topic buttons on Home (``GET /api/meetings/topics``) all read it, so a button never lists a
card with another label. Counts and coverage: ``web_docs/docs/development/home-decisions-first.md``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class DecisionTopic:
    """One topic: its id in an address, its plain name, and the words of a theme that belong to it."""

    slug: str
    label: str
    words: re.Pattern[str]


def _topic(slug: str, label: str, words: str) -> DecisionTopic:
    return DecisionTopic(slug, label, re.compile(words, re.IGNORECASE))


# In the order the buttons are shown, which is also the order the rules are read in. The order says nothing about size.
DECISION_TOPICS: tuple[DecisionTopic, ...] = (
    _topic(
        "housing-and-zoning",
        "Housing and zoning",
        r"zoning|land use|land management|land subdivision|housing|residential|real (?:estate|property)|property rights"
        r"|building codes|development review|^(?:urban |community |comprehensive )?planning\b|^urban development|^development$",
    ),
    _topic(
        "public-safety",
        "Public safety",
        r"public (?:safety|order)|emergency|police|criminal justice|disaster|fire protection|school safety",
    ),
    _topic(
        "taxes-and-spending",
        "Taxes and spending",
        r"budget|financ|fiscal|tax(?:es|ation)?\b|revenue|procurement|pension|loan administration",
    ),
    _topic("health", "Health and social services", r"health|social services|human services|substance abuse|(?:public|child) welfare"),
    _topic(
        "schools",
        "Schools and education",
        r"^education|^school|curriculum|enrollment|student",
    ),
    _topic("streets-and-transit", "Streets and transit", r"transport|traffic|transit\b|mobility"),
    _topic("parks-and-recreation", "Parks and recreation", r"\bparks?\b|recreation|sports?\b|athletics"),
    _topic(
        "business-and-jobs",
        "Business and jobs",
        r"economic|business|commercial|workforce development|alcohol|^licensing|tourism",
    ),
    _topic("technology", "Technology", r"technolog|telecommunications"),
    _topic(
        "public-works-and-utilities",
        "Public works and utilities",
        r"infrastructure|public (?:works|buildings|facilities|utilities)|utilit|water|sewer|flood|energy|waste|^facilit|capital improvement"
        r"|^construction",
    ),
    _topic(
        "environment",
        "Environment",
        r"environment|conservation|climate|sustainability|coastal|wildlife|agriculture",
    ),
    _topic(
        "how-government-runs",
        "How government runs",
        r"govern|administrat|^legal|regulat|compliance|public policy|^policy|legislation|elections?\b|civic (?:engagement|leadership)"
        r"|public engagement|community engagement|communications?$|personnel|human resources|labor relations|appointments"
        r"|^operations$|municipal operations|intergovernmental",
    ),
)

_BY_SLUG = {t.slug: t for t in DECISION_TOPICS}


def topic_of(theme: str | None) -> DecisionTopic | None:
    """The topic a theme's wording belongs to, or None when no rule fits it."""
    text = " ".join((theme or "").replace("_", " ").split())
    if not text:
        return None
    return next((t for t in DECISION_TOPICS if t.words.search(text)), None)


def topic_by_slug(slug: str | None) -> DecisionTopic | None:
    return _BY_SLUG.get((slug or "").strip().lower())


def themes_for(slug: str, themes: Iterable[str | None]) -> list[str]:
    """The wordings on record that belong to one topic: what the filter asks the table for."""
    return sorted({t for t in themes if t and (topic := topic_of(t)) is not None and topic.slug == slug})
