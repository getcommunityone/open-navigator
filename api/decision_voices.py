"""The people inside a decision's own record, before it is served (#5610).

A decision's ``human_element`` and ``competing_views`` name who spoke by a speaker id written from their name
("karen_whitfield_resident_tuscaloosa"), and tell residents' stories. The page shortened those ids itself, so the full names
still reached every reader's browser. ``shorten_voices`` runs before the site's own name filter:

- **Ids.** A resident's id keeps the first name and an initial (``redact_speaker_slug``). An official's stays. At a school
  board no resident is named at all.
- **Text.** The id says exactly what the resident is called, so a name the general filter can miss ("Whitfield said") is
  shortened wherever the record repeats it. When the id doesn't say which word is the first name, the text says "a resident".
- **Sensitive details.** A story about health, disability, age, faith and the like (``core_lib.privacy.sensitive``) loses its
  name and its id. The story itself stays.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Any

from core_lib.privacy.name_order import first_and_last
from core_lib.privacy.names import official_name_key
from core_lib.privacy.ordinary_words import is_ordinary
from core_lib.privacy.sensitive import a_resident, is_sensitive, without_names

from api.routes.decision_people import parse_slug, redact_speaker_slug

ID_KEYS = frozenset({"person_id", "speaker_id", "held_by"})
BLOBS = ("human_element", "competing_views", "smart_brevity")
_STORY_TEXTS = ("story_headline", "story_detail", "why_it_mattered_to_the_decision", "evidence_quote")
_SUFFIXES = frozenset({"sr", "jr", "ii", "iii", "iv"})
_TITLE = re.compile(r"(?:Mr|Mrs|Ms|Miss|Dr)\.?")


def _ids(x: Any) -> Iterator[str]:
    """Every speaker id inside a JSON value."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ID_KEYS:
                yield from (s for s in (v if isinstance(v, list) else [v]) if isinstance(s, str))
            else:
                yield from _ids(v)
    elif isinstance(x, list):
        for v in x:
            yield from _ids(v)


def _map_text(x: Any, change: Callable[[str], str]) -> Any:
    """``x`` with every string but the ids changed."""
    if isinstance(x, str):
        return change(x)
    if isinstance(x, list):
        return [_map_text(v, change) for v in x]
    if isinstance(x, dict):
        return {k: v if k in ID_KEYS else _map_text(v, change) for k, v in x.items()}
    return x


def _is_official(slug: str) -> bool:
    return redact_speaker_slug(slug) == slug


def _name_words(slug: str, place: str | None) -> tuple[str, ...]:
    """A resident's name as the id gives it, lower case, in the id's order; () when it holds no whole name."""
    p = parse_slug(slug, place)
    words = tuple(t for t in (p.name_tokens if p and not p.minor else ()) if t not in _SUFFIXES)
    return words if len(words) >= 2 and all(len(w) > 1 for w in (words[0], words[-1])) else ()


def _whole_name(words: tuple[str, ...]) -> re.Pattern[str]:
    """"Karen Whitfield", "Karen Ann Whitfield", "Whitfield, Karen" or "Whitfield Karen", in any case."""
    a, b = re.escape(words[0]), re.escape(words[-1])
    return re.compile(rf"\b(?:{a}(?:\s+\w+\.?)?\s+{b}|{b},?\s+{a})\b", re.IGNORECASE)


def _shortener(words: tuple[str, ...], place: str | None) -> Callable[[str], str]:
    """A change that shortens one resident's name in a text."""
    order = first_and_last(words)
    first, last = order or (words[0], words[-1])
    shown = f"{first.capitalize()} {last[0].upper()}."
    whole = _whole_name((first, last))
    place_words = set(re.findall(r"[a-z]+", (place or "").lower()))
    alone = None
    if order and len(last) > 2 and last not in place_words and not is_ordinary(last):
        # A last name by itself, but not inside a longer name ("Whitfield Farms", "Dana Whitfield").
        alone = re.compile(rf"(?<![\w-]){re.escape(last.capitalize())}\b(?!\s+[A-Z])(?!-)")

    def change(text: str) -> str:
        text = whole.sub(shown if order else a_resident, text)
        if alone is None:
            return text

        def lone(m: re.Match[str]) -> str:
            before = m.string[: m.start()].rstrip().rsplit(" ", 1)[-1]
            if _TITLE.fullmatch(before):
                return f"{m.group(0)[0]}."
            if before[:1].isupper() and before[-1] not in ".!?:,;":
                return m.group(0)  # the end of somebody else's name, or of a place's
            return shown

        return alone.sub(lone, text)

    return change


def _shorten_ids(x: Any, school_board: bool) -> None:
    """Every speaker id inside a JSON value, shortened in place."""

    def one(s: Any) -> Any:
        if not isinstance(s, str) or _is_official(s):
            return s
        return None if school_board else redact_speaker_slug(s)

    if isinstance(x, list):
        for v in x:
            _shorten_ids(v, school_board)
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in ID_KEYS:
                _shorten_ids(v, school_board)
            elif isinstance(v, list):
                x[k] = [s for s in map(one, v) if s]
            else:
                x[k] = one(v)


def _unname_story(story: dict[str, Any], words: tuple[str, ...]) -> None:
    """A resident's story about something sensitive, without the id and without the name the id gives (``words``)."""
    if not is_sensitive(*(story[k] for k in _STORY_TEXTS if isinstance(story.get(k), str))):
        return
    story["person_id"] = None
    if not words:
        return
    for k in _STORY_TEXTS:
        if isinstance(story.get(k), str):
            story[k] = without_names(story[k], [_whole_name(words), *(w for w in words if not is_ordinary(w))])


def shorten_voices(
    data: dict[str, Any],
    *,
    place: str | None,
    school_board: bool,
    officials: frozenset[Any] = frozenset(),
    text_keys: tuple[str, ...] = ("headline", "decision_statement"),
) -> None:
    """Shorten, in place, every resident the decision's JSON names: the ids, the text, and the stories about something
    sensitive. ``officials`` are the name keys of the place's officials (``privacy_redaction.officials_for``)."""
    residents: dict[str, tuple[str, ...]] = {}
    for slug in dict.fromkeys(s for key in BLOBS for s in _ids(data.get(key))):
        words = _name_words(slug, place)
        if not _is_official(slug) and (not words or official_name_key(" ".join(words)) not in officials):
            residents[slug] = words
    changes = [_shortener(words, place) for words in residents.values() if words]

    def change(text: str) -> str:
        for c in changes:
            text = c(text)
        return text

    human = data.get("human_element")
    stories = human.get("personal_stories") if isinstance(human, dict) else None
    for story in stories if isinstance(stories, list) else []:
        slug = story.get("person_id") if isinstance(story, dict) else None
        if isinstance(slug, str) and slug in residents:
            _unname_story(story, residents[slug])
    for key in (*BLOBS, *text_keys):
        if changes and data.get(key):
            data[key] = _map_text(data[key], change)
    for key in BLOBS:
        _shorten_ids(data.get(key), school_board)
