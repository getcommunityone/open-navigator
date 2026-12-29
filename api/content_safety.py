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

# Words spoken at a meeting (#5492): strong language, slurs, threats and the hardest subjects, on top of the listing
# terms. Home quotes a speaker word for word, so a quote that holds any of these is left out. Some of these words come up
# in ordinary civic talk ("a suicide prevention line"); a quote is still left out, because Home needs only a few quotes
# and when in doubt a quote is not shown.
_SPEECH_TERMS = (
    r"f+u+c+k+\w*",
    r"motherf\w*",
    r"(bull)?shit\w*",
    r"bitch\w*",
    r"ass ?holes?",
    r"bastards?",
    r"dick(head|heads)?",
    r"pussy",
    r"cunt\w*",
    r"whores?",
    r"sluts?",
    r"(god)?damn\w*",
    r"piss(ed)? off",
    r"n[i1]gg\w*",
    r"f[a4]gg?(ot|ots)?",
    r"k[i1]kes?",
    r"sp[i1]cs?",
    r"ch[i1]nks?",
    r"wetbacks?",
    r"retard(ed|s)?",
    r"trann(y|ies)",
    r"(kill|shoot|hang|lynch|stab|beat) (him|her|them|you|those|these|all)",
    r"should be (shot|hanged|hung|killed|lynched)",
    r"go back to (your|their) (own )?country",
    r"rap(e|ed|es|ing|ist|ists)",
    r"molest\w*",
    r"pedophil\w*",
    r"suicid\w*",
    r"genocid\w*",
)

UNSAFE_PG_PATTERN = r"\y(" + "|".join(_TERMS) + r")\y"
UNSAFE_SPEECH_PG_PATTERN = r"\y(" + "|".join(_TERMS + _SPEECH_TERMS) + r")\y"
_UNSAFE_SPEECH_RE = re.compile(
    r"\b(?:" + "|".join(_TERMS + _SPEECH_TERMS) + r")\b", re.IGNORECASE
)
_UNSAFE_RE = re.compile(r"\b(?:" + "|".join(_TERMS) + r")\b", re.IGNORECASE)


def is_unsafe(*texts: str | None) -> bool:
    """True when any of the texts holds an unsafe word or phrase."""
    return any(_UNSAFE_RE.search(t) for t in texts if t)


def safe_sql(*columns: str) -> str:
    """SQL that keeps a row whose text columns hold no unsafe word. The column names are ours, never a reader's."""
    text = " || ' ' || ".join(f"coalesce({c}, '')" for c in columns)
    return f"({text}) !~* '{UNSAFE_PG_PATTERN}'"


def is_unsafe_speech(*texts: str | None) -> bool:
    """True when any of the texts holds a listing term or a spoken one (``_SPEECH_TERMS``). For verbatim quotes."""
    return any(_UNSAFE_SPEECH_RE.search(t) for t in texts if t)


def safe_speech_sql(*columns: str) -> str:
    """``safe_sql`` with the spoken terms as well, for columns that hold a speaker's own words."""
    text = " || ' ' || ".join(f"coalesce({c}, '')" for c in columns)
    return f"({text}) !~* '{UNSAFE_SPEECH_PG_PATTERN}'"
