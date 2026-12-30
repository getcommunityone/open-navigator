"""Whether a text touches a sensitive subject (AGENTS.md, "Privacy and data ethics"; #5610).

Health, disability, age, faith, race and ethnicity, immigration, orientation, what was done to a victim, a criminal record and
money troubles are never tied to a private person. ``is_sensitive`` reads the words; whoever serves the text takes the name
and the id away (``api/decision_voices.py``). What was said stays: it is the public record.
"""

from __future__ import annotations

import re

from core_lib.privacy.obituary import FAITH_WORDS, HEALTH_WORDS

_MORE = re.compile(
    r"\b("
    # health and disability
    r"mental health|mental illness|physical(?:ly)? (?:limitations?|disab\w+)|disab(?:led|ility|ilities)|wheelchairs?|autis\w+|"
    r"surger(?:y|ies)|anxiety|panic attacks?|ptsd|bipolar|schizophreni\w+|epilep\w+|seizures?|asthma\w*|migraines?|vertigo|"
    r"tinnitus|hearing (?:loss|aids?)|blind|deaf|medical(?:ly)? (?:condition|issue|need|fragile)s?|health (?:condition|issue|problem)s?|"
    r"diagnos\w+|medications?|hospitali[sz]\w+|pregnan\w+|miscarriages?|special needs|elderly|in recovery|sober|sobriety|rehab|"
    r"heart (?:condition|problem|trouble|transplant)s?|pacemaker|parkinson\w*|arthritis|allerg(?:y|ies)|chronic (?:pain|condition)s?|"
    r"mobility (?:issue|problem|impairment|limitation|challenge)s?|sick leave|"
    r"recover(?:y journey|ing (?:alcoholic|addict|from))|alcoholics?|addicts?|addicted|"
    # what was done to somebody
    r"sexual(?:ly)? (?:assault|abuse)\w*|raped?|domestic (?:violence|abuse)|"
    # age, a child's too: a minor is never named
    r"\d{1,3}[- ]years?[- ]old|age[ds]? \d{1,3}|in (?:his|her|their|my) (?:mid-|late |early )?[6-9]0s|"
    # race and ethnicity
    r"african[- ]american|asian[- ]american|mexican[- ]american|native american|hispanic|latin[oax]s?|(?:person|people|man|woman) of color|"
    r"(?-i:Black|White|Asian|Indigenous) (?:people|person|m[ae]n|wom[ae]n|mothers?|fathers?|famil(?:y|ies)|residents?|neighbou?rs?|homeowners?)|"
    # immigration, orientation, criminal record, money troubles
    r"undocumented|immigrants?|asylum|refugees?|deport\w*|gay|lesbian|bisexual|transgender|queer|lgbtq?\+?|conversion therapy|"
    r"convict\w*|felon\w*|arrested|on (?:probation|parole)|incarcerat\w*|in (?:jail|prison)|(?-i:OWI|DUI|DWI)|"
    r"bankrupt\w*|foreclos\w*|evict\w*|homeless|homelessness|food stamps|on disability|fixed income"
    r")\b",
    re.IGNORECASE,
)
# The same words about something else: "a 60-year-old building", "in good faith".
_NOT_ABOUT_A_PERSON = re.compile(
    r"\b(?:\d{1,3}[- ]years?[- ]old (?:\w+ )?(?:barns?|bridges?|buildings?|codes?|contracts?|homes?|houses?|laws?|ordinances?|pipes?|plans?|"
    r"plants?|roads?|roofs?|schools?|structures?|systems?|trees?)|(?:good|bad) faith)\b",
    re.IGNORECASE,
)


def is_sensitive(*texts: str | None) -> bool:
    """True when a text speaks of health, disability, age, faith, race, immigration, orientation, a victim, a criminal record
    or money troubles."""
    return any(t and _touches(t) and _touches(_NOT_ABOUT_A_PERSON.sub("", t)) for t in texts)


def _touches(text: str) -> bool:
    return bool(_MORE.search(text) or HEALTH_WORDS.search(text) or FAITH_WORDS.search(text))
