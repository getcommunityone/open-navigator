"""The site's own topics that match a search's words (#5568).

A topic search used to answer only with themes raised in single meetings, which open a decision or a meeting. A reader
who types "data centers" is looking for the topic itself: its page and its Follow button. This module finds it by name
or by the words the topic covers, from the same seed the topic list is built from (``curated_topics.csv``), and only
among the topics that are switched on (``topic_activation.csv``). It reads no database, so the list and its count
can't disagree.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from api import topic_registry

_WORD = re.compile(r"[a-z0-9]+")
# Words that say nothing about a topic, and words so general that only a topic's own name may match on them.
_SKIP = frozenset({"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to"})
_GENERAL = frozenset({
    "board", "center", "city", "community", "county", "local", "meeting", "new", "plan", "program", "public",
    "school", "service", "state", "town",
})
MAX_WORDS_SHOWN = 2


@dataclass(frozen=True)
class TopicMatch:
    slug: str
    name: str
    evidence: str  # why it matched, with the matching words in <mark>


def _tokens(text: str) -> tuple[str, ...]:
    """Lower-case words without the small ones, each without a plural s ("Data centers" -> data, center)."""
    words = _WORD.findall((text or "").lower().replace("'", ""))
    return tuple(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words if w not in _SKIP)


@lru_cache(maxsize=1)
def _active_topics(path: Path = topic_registry._SEED) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    """(slug, name, the words it covers) for each topic that is switched on."""
    active = topic_registry.ACTIVE_CURATED
    with path.open(newline="", encoding="utf-8") as fh:
        return tuple(
            (r["query_id"].strip(), r["name"].strip(), tuple(k.strip() for k in (r["keywords"] or "").split("|") if k.strip()))
            for r in csv.DictReader(fh)
            if active is None or r["query_id"].strip() in active
        )


def _mark(text: str, words: frozenset[str]) -> str:
    return re.sub(r"[A-Za-z0-9']+", lambda m: f"<mark>{m.group()}</mark>" if set(_tokens(m.group())) & words else m.group(), text)


def matching_topics(query: str | None) -> list[TopicMatch]:
    """Topics whose name holds every word typed, then topics whose covered words do.

    A covered word counts when the typed words are the whole of it ("airbnb"), or when at least two of the topic's
    words hold them ("dental": dental care, dental clinic). One passing mention ("school zone" for "school") isn't a
    match.
    """
    asked = frozenset(_tokens(query or ""))
    if not asked:
        return []
    by_name: list[TopicMatch] = []
    by_words: list[TopicMatch] = []
    for slug, name, covers in _active_topics():
        if asked <= set(_tokens(name)):
            by_name.append(TopicMatch(slug, name, _mark(name, asked)))
            continue
        if asked <= _GENERAL:
            continue
        hits: dict[tuple[str, ...], str] = {}
        for phrase in covers:
            key = _tokens(phrase)
            if asked <= set(key):
                hits.setdefault(key, phrase)
        whole = [p for key, p in hits.items() if set(key) == asked]
        if whole or len(hits) >= 2:
            shown = (whole + [p for p in hits.values() if p not in whole])[:MAX_WORDS_SHOWN]
            by_words.append(TopicMatch(slug, name, "Covers " + ", ".join(_mark(p, asked) for p in shown)))
    return by_name + by_words
