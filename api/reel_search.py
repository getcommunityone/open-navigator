"""Search over the clips of Reels (#5589). Pure, so it is tested without a mock.

Only the words we serve are searched: ``list_reels`` hands over the clips *after* the name and address filter, so a
resident's surname that the site shortens to an initial, or a home address it takes out, finds nothing.

Every word asked has to be in the clip: in its headline, the decision's sentence, the place, the body or the state. A word
of five letters or more is found anywhere in a longer one ("water" in "stormwater", "zoning" in "rezoning"); a shorter one
only where a word starts, so "rent" doesn't find "current"; a single letter only on its own. ``markWords`` in
``web_app/src/utils/reelChoice.ts`` marks the place by the same rule.
"""

from __future__ import annotations

import re
from typing import Any

from core_lib.privacy.names import ADDRESS_MASK

ANYWHERE = 5
_WORD = re.compile(r"[^\W_]+")


def search_words(q: str) -> list[str]:
    """The reader's words, each once: "Mobile, AL" is mobile and al, "short-term" is short and term."""
    return list(dict.fromkeys(_WORD.findall(q.casefold())))


def _pattern(word: str) -> str:
    # ``search_words`` leaves letters and digits only, so there is nothing to escape.
    if len(word) >= ANYWHERE:
        return word
    return rf"(?<![^\W_]){word}" + (r"(?![^\W_])" if len(word) == 1 else "")


def _found(word: str, text: str | None) -> bool:
    # The mask is ours, not the record's: "address" doesn't find every clip with an address taken out.
    return bool(text) and re.search(_pattern(word), text.replace(ADDRESS_MASK, " "), re.IGNORECASE) is not None


def is_match(clip: Any, words: list[str]) -> bool:
    """Whether every word is in the clip. No words, no match."""
    texts = (clip.headline, clip.decision_statement, clip.jurisdiction_name, clip.body_name, clip.state, clip.state_code)
    return bool(words) and all(any(_found(w, t) for t in texts) for w in words)


def matched_text(clip: Any, words: list[str]) -> str | None:
    """The headline, or the decision's sentence when more of the words are in it, with ``<mark>`` around them. Null when the
    match is only in the place, the body or the state."""
    count, _, text = max(
        (sum(_found(w, t) for w in words), first, t or "") for first, t in ((1, clip.headline), (0, clip.decision_statement))
    )
    if not count:
        return None
    longest_first = "|".join(_pattern(w) for w in sorted(words, key=len, reverse=True))
    return re.sub(f"({longest_first})", r"<mark>\1</mark>", text, flags=re.IGNORECASE)
