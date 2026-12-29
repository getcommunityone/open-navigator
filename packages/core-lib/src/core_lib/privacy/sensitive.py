"""Sensitive details are never tied to a private person (AGENTS.md, "Privacy and data ethics"; #5610).

A speaker who mentions an illness, a disability or an age is not shown beside it. What they said stays: it is the public
record. The name goes, so the line reads "a resident" instead of "Karen W.".

``is_sensitive(text)`` says whether a text touches one of those subjects. ``without_names(text)`` takes the shortened names
("Karen W.", "Mr. W.") out of a text the name filter has already read. An official's name is written in full there, so it
stays.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from core_lib.privacy.obituary import FAITH_WORDS, HEALTH_WORDS

_MORE = re.compile(
    r"\b("
    # health and disability
    r"mental health|mental illness|physical(?:ly)? (?:limitations?|disab\w+)|disab(?:led|ility|ilities)|wheelchairs?|autis\w+|"
    r"surger(?:y|ies)|anxiety|panic attacks?|ptsd|bipolar|schizophreni\w+|epilep\w+|seizures?|asthma\w*|migraines?|vertigo|"
    r"tinnitus|hearing (?:loss|aids?)|blind|deaf|medical(?:ly)? (?:condition|issue|need|fragile)s?|health (?:condition|issue|problem)s?|"
    r"diagnos\w+|medications?|hospitali[sz]\w+|pregnan\w+|miscarriages?|special needs|elderly|in recovery|sober|rehab|"
    # age
    r"\d{2,3}[- ]years?[- ]old|age[ds]? \d{2,3}|in (?:his|her|their|my) (?:mid-|late |early )?[6-9]0s|"
    # immigration, orientation, criminal record, money troubles
    r"undocumented|immigrants?|asylum|refugees?|deport\w*|gay|lesbian|bisexual|transgender|queer|lgbtq?\+?|"
    r"convict\w*|felon\w*|arrested|on (?:probation|parole)|incarcerat\w*|in (?:jail|prison)|"
    r"bankrupt\w*|foreclos\w*|evict\w*|homeless|food stamps|on disability|fixed income"
    r")\b",
    re.IGNORECASE,
)

_TITLE = r"(?:Mr|Mrs|Ms|Miss|Dr)\.?"
# "Plan B." and "Section A." end a sentence the way a shortened name does.
_NOT_A_NAME = (
    "Plan|Option|Phase|Section|Part|Exhibit|Group|Unit|Zone|District|Ward|Item|Schedule|Tier|Class|Type|Lot|Building|Route|"
    "Avenue|Street|Appendix|Title|Vitamin|Hepatitis|Level|Grade|Room|Area|Category|Washington"
)
# What the name filter leaves of a private name: "Karen W.", "Mary-Ann W.", "Mr. W.".
_SHORT_NAME = re.compile(rf"\b(?:(?:{_TITLE} )?(?!(?:{_NOT_A_NAME})\b)[A-Z][a-zA-Z'’-]+|{_TITLE}) [A-Z]\.(?!\w)")
_ONE_NAME = rf"\b(?:{_TITLE} )?{{}}\b"


def is_sensitive(*texts: str | None) -> bool:
    """True when a text speaks of health, disability, age, faith, immigration, orientation, a criminal record or money
    troubles."""
    return any(t and (_MORE.search(t) or HEALTH_WORDS.search(t) or FAITH_WORDS.search(t)) for t in texts)


def without_names(text: str, names: Iterable[str | re.Pattern[str]] = ()) -> str:
    """``text`` with every shortened name read as "a resident". ``names`` are more to take out: a pattern, or a single word
    of a name, which counts only with a capital."""
    patterns = [
        n if isinstance(n, re.Pattern) else re.compile(_ONE_NAME.format(re.escape(n.capitalize())))
        for n in names
        if isinstance(n, re.Pattern) or len(n) > 1
    ]
    for pattern in [*patterns, _SHORT_NAME]:
        text = pattern.sub(a_resident, text)
    return text


def a_resident(m: re.Match[str]) -> str:
    """The words that replace a name, with a capital at the start of a sentence."""
    before = m.string[: m.start()].rstrip()
    return "A resident" if not before or before[-1] in ".!?:" else "a resident"
