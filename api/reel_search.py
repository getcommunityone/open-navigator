"""Search over the clips of Reels (#5589).

Only the words we serve are searched, after the name and address filter: a resident's surname that the site shortens to an
initial, or a home address it takes out, finds nothing.

Every word asked has to be in the clip: in its headline, the decision's sentence, the place, the body, the state or the name
of one of its topics. A word of five letters or more is found anywhere in a longer one ("water" in "stormwater", "zoning" in
"rezoning"); a shorter one only where a word starts, so "rent" doesn't find "current"; a single letter only on its own.
``markWords`` in ``web_app/src/utils/reelChoice.ts`` marks the place by the same rule.
"""

from __future__ import annotations

import re
from typing import Any

from core_lib.privacy.names import ADDRESS_MASK

from api import privacy_redaction
from api.content_safety import is_unsafe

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


#: Where a clip is from. The name and address filter never changes these.
_WHERE = ("jurisdiction_name", "body_name", "state", "state_code")
_SEARCHED = ("headline", "decision_statement", *_WHERE)


def is_match(clip: Any, words: list[str], fields: tuple[str, ...] = _SEARCHED) -> bool:
    """Whether every word is in ``fields`` of the clip or the name of one of its topics. No words, no match. A topic's name
    is our own label, so the name and address filter never changes it."""
    texts = [getattr(clip, f) for f in fields] + [t.name for t in clip.topics]
    return bool(words) and all(any(_found(w, t) for t in texts) for w in words)


def matched_text(clip: Any, words: list[str]) -> str | None:
    """The headline, or the decision's sentence when more of the words are in it, with ``<mark>`` around them. Null when the
    match is only in the place, the body, the state or a topic's name that isn't the headline."""
    count, _, text = max(
        (sum(_found(w, t) for w in words), first, t or "") for first, t in ((1, clip.headline), (0, clip.decision_statement))
    )
    if not count:
        return None
    longest_first = "|".join(_pattern(w) for w in sorted(words, key=len, reverse=True))
    return re.sub(f"({longest_first})", r"<mark>\1</mark>", text, flags=re.IGNORECASE)


#: What the filter changes on a clip, and what its answer depends on.
_FILTERED = ("headline", "decision_statement", "outcome")
_READ = ("reel_id", *_FILTERED, "jurisdiction_name", "state_code", "body_name")
#: Clips already filtered: ``_READ`` as recorded, to ``_FILTERED`` as served. The filter takes about a millisecond a clip, so
#: without this every search on a common word would take seconds. It starts again with each new list of officials (hourly).
_served: dict[str, Any] = {"officials": None, "clips": {}}


async def _filter(clips: list[Any]) -> None:
    """Put the clips' words through the name and address filter, in place."""
    await privacy_redaction.ensure_officials()
    officials = privacy_redaction.current_officials_snapshot()[0]
    if _served["officials"] is not officials:
        _served.update(officials=officials, clips={})
    known = _served["clips"]
    keys = [tuple(getattr(c, f) for f in _READ) for c in clips]
    new = [(key, c) for key, c in zip(keys, clips, strict=True) if key not in known]
    await privacy_redaction.redact_response([c for _, c in new], privacy_redaction.SNIPPET_FIELDS | {"outcome"})
    known.update((key, tuple(getattr(c, f) for f in _FILTERED)) for key, c in new)
    for key, c in zip(keys, clips, strict=True):
        for field, words in zip(_FILTERED, known[key], strict=True):
            setattr(c, field, words)


async def search_clips(clips: list[Any], q: str, limit: int, offset: int) -> tuple[list[Any], int]:
    """One page of the clips whose served words match, in the order given, each with its ``matched_text``; and how many match.

    The first look, at the words as recorded, only saves the filter work on clips that can't match. The second, after the
    filter, is the one that counts. A search can show the decision's sentence, so a clip whose sentence has unsafe words is
    never found by one.
    """
    words = search_words(q)
    if not words:
        return [], 0
    # The filter leaves an initial ("Johnathan P.") where the record has a surname, so the first look can't judge one letter.
    first = [w for w in words if len(w) > 1]
    near = [c for c in clips if (not first or is_match(c, first)) and not is_unsafe(c.decision_statement)]
    # Topic clips hold only curated topic and government names (never resident text), so skip _filter on them here;
    # list_reels still runs redact_response on the served page.
    # "Mobile" or "city council" is found by where the clip is from, whatever the filter does to its words.
    await _filter([c for c in near if getattr(c, "kind", "decision") != "topic" and not is_match(c, words, _WHERE)])
    found = [c for c in near if is_match(c, words)]
    page = found[offset : offset + limit]
    await _filter([c for c in page if getattr(c, "kind", "decision") != "topic" and is_match(c, words, _WHERE)])
    for c in page:
        c.matched_text = matched_text(c, words)
    return page, len(found)
