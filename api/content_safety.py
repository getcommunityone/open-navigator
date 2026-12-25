"""One test for listing text that isn't safe for a general civic audience (AGENTS.md, "Content safety"; #5252).

Third-party listings (events, help) come from other people's calendars and directories. A row whose words match is left
out of the search and the events list, and out of their counts. When in doubt a listing is left out, not shown.
"""

from __future__ import annotations

import re

# Whole words and phrases, lower case. Plain regex that Python and Postgres read alike; ``\\y`` is Postgres's word edge.
_TERMS = (
    r"porn\w*",
    r"xxx",
    r"nsfw",
    r"nud(e|es|ity|ist|ists)",
    r"topless",
    r"strip ?(club|clubs|tease|per|pers|show)",
    r"striptease",
    r"sex (show|party|club|work|toys?)",
    r"sexually explicit",
    r"erotic\w*",
    r"escort (service|services|agency)",
    r"adult (entertainment|film|films|video|videos|only|store)",
    r"adults[ -]only",
    r"onlyfans",
    r"fetish\w*",
    r"bdsm",
    r"gore (film|films|movie|movies|video|videos|fest)",
    r"snuff film",
    r"how to (kill|hang) yourself",
    r"pro[ -]ana",
    r"white (power|pride)",
    r"online casino",
    r"free crypto",
    r"payday loans?",
)

UNSAFE_PG_PATTERN = r"\y(" + "|".join(_TERMS) + r")\y"
_UNSAFE_RE = re.compile(r"\b(?:" + "|".join(_TERMS) + r")\b", re.IGNORECASE)


def is_unsafe(*texts: str | None) -> bool:
    """True when any of the texts holds an unsafe word or phrase."""
    return any(_UNSAFE_RE.search(t) for t in texts if t)


def safe_sql(*columns: str) -> str:
    """SQL that keeps a row whose text columns hold no unsafe word. The column names are ours, never a reader's."""
    text = " || ' ' || ".join(f"coalesce({c}, '')" for c in columns)
    return f"({text}) !~* '{UNSAFE_PG_PATTERN}'"
