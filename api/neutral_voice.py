"""Keep the AI summary's goals and judgements out of our own voice (release review v1.0.0-rc.1).

A decision's ``smart_brevity`` is written by a model. Its "Why it matters" and "The big picture" fields often state an
aim or a verdict as if we held it ("ensuring data centers are integrated thoughtfully", "local governments are
grappling with how to regulate this industry"). AGENTS.md (#4493) asks for plain, measured words in our voice: say what
the record shows, never a goal or judgement of our own.

At serve time, for ``why_it_matters`` and ``big_picture``:

1. A sentence in quotation marks, or one that attributes a speaker ("the chair said"), is kept as it is.
2. A trailing ", ensuring ..." clause is trimmed, so the fact before it stays.
3. A sentence that still states a goal or judgement in our voice is dropped. "Ensure" counts only where it states an
   aim: not after "that", "to", "which", "this", "it" or "will", and not in a sentence that carries a figure, since
   those say what a measure does.

A field left empty becomes ``None``, which hides its callout on the page. The AI text is never rewritten: a sentence is
kept, trimmed of its trailing clause, or dropped.
"""

from __future__ import annotations

import re
from typing import Any

#: The smart_brevity fields read in our own voice.
SITE_VOICE_FIELDS: tuple[str, ...] = ("why_it_matters", "big_picture")

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_QUOTED = re.compile(r"[\"“”]")
_ATTRIBUTED = re.compile(r"\b(said|says|told|argued|according to)\b", re.IGNORECASE)
# The clause runs to the end of the sentence, so a decimal inside it ("covers 2.5 years") is not cut in half.
_TRAILING_CLAUSE = re.compile(
    r",\s*(ensuring|thereby|while ensuring|helping to ensure)\b.*?(?=[.!?]?$)", re.IGNORECASE | re.DOTALL
)
# "Ensure" states an aim in our voice ("Ensures development aligns with city planning"), except where it says what a
# measure does: after "that", "to", "which", "this", "it" or "will" ("equipment that ensures firefighters have
# adequate air supply", "requires adjustments to ensure shared driveway access"), or in a sentence that carries a
# figure ("This agreement ensures the road will be improved, with the city's contribution capped at $400,000.").
_ENSURE = re.compile(
    r"\b(?<!\bthat\s)(?<!\bto\s)(?<!\bwhich\s)(?<!\bthis\s)(?<!\bit\s)(?<!\bwill\s)ensur(e|es|ing)\b",
    re.IGNORECASE,
)
_FIGURE = re.compile(r"\d")
_JUDGEMENT = re.compile(
    r"\b("
    r"thoughtful(ly)?"
    r"|responsibl(e(?!\s+for\b)|y)"  # "responsible for maintenance" is a fact, not a verdict
    r"|wisely"
    r"|appropriately"
    r"|strik(e|es|ing) a balance"
    r"|balanc(e|es|ing)\b[^.!?]*\b(with|against)"
    r"|grappl(e|es|ing)"
    r"|maximi[sz]e benefits"
    r")\b",
    re.IGNORECASE,
)


def neutral_sentences(text: str | None) -> str | None:
    """Return ``text`` without the sentences that state a goal or judgement in our voice, or ``None`` if none is left."""
    if not isinstance(text, str) or not text.strip():
        return None
    kept: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        if not sentence:
            continue
        if _QUOTED.search(sentence) or _ATTRIBUTED.search(sentence):
            kept.append(sentence)
            continue
        trimmed = _TRAILING_CLAUSE.sub("", sentence).strip()
        if _JUDGEMENT.search(trimmed) or (_ENSURE.search(trimmed) and not _FIGURE.search(trimmed)):
            continue
        if trimmed:
            kept.append(trimmed)
    out = " ".join(kept).strip()
    return out or None


def drop_site_voice_sentences(smart_brevity: Any) -> Any:
    """Apply :func:`neutral_sentences` to the site-voice fields of a parsed ``smart_brevity`` dict.

    Anything that is not a dict (``None``, a string the parser could not read) is returned unchanged.
    """
    if not isinstance(smart_brevity, dict):
        return smart_brevity
    out = dict(smart_brevity)
    for field in SITE_VOICE_FIELDS:
        if field in out and isinstance(out[field], str):
            out[field] = neutral_sentences(out[field])
    # When nothing is left to show, say so: a dict of empty fields would draw bare headings on the page.
    if not any(_has_text(v) for v in out.values()):
        return None
    return out


def _has_text(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True
