"""Leg 1 of the external-framing check (#2107): how news frames a topic, next to our propositions. No model.

Design: ``web_docs/docs/development/proposition-external-framing-design.md``. For one topic, given the on-topic items
(news titles and snippets today, Reddit posts once the owner's app exists) and the topic's propositions, this reports:

* **Vocabulary**: the two- and three-word phrases most items use, each with the number of items it appears in, a flag
  when none of the topic's propositions or keywords uses it, and one quoted example.
* **Coverage**: per proposition, the share of on-topic items that name what it is about (every key word of its verb
  phrase, matched by word stem), with one quoted example.

Everything is counted from the items' own words; quotes are internal evidence for a proposed wording change and are
never served on the site. Nothing here changes a proposition: the report feeds issues for the proposition owner.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from llm.typesafe.propositions import Proposition
from llm.typesafe.topic_lean import keyword_pattern

#: Words that never start or end a phrase, and never count as a proposition's key word.
STOPWORDS = frozenset(
    [
        "a",
        "about",
        "after",
        "against",
        "all",
        "also",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "before",
        "being",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "more",
        "most",
        "new",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "out",
        "over",
        "own",
        "says",
        "said",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "under",
        "up",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)

#: Policy verbs every proposition starts with. They say which way, not what about, so they aren't key words.
POLICY_VERBS = frozenset(
    [
        "adopt",
        "allow",
        "amend",
        "approve",
        "authorize",
        "ban",
        "create",
        "end",
        "expand",
        "extend",
        "fund",
        "increase",
        "limit",
        "lower",
        "prohibit",
        "raise",
        "reduce",
        "regulate",
        "remove",
        "repeal",
        "require",
        "restrict",
        "support",
    ]
)

_TOKEN = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)*")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall((text or "").lower())


def stem(word: str) -> str:
    """A crude stem, enough to match "rentals" to "rental" and "zoning" to "zone"."""
    w = word.lower()
    for suffix in ("ings", "ing", "ers", "ies", "ied", "es", "ed", "er", "s"):
        if len(w) - len(suffix) >= 3 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def key_words(prop: Proposition) -> tuple[str, ...]:
    """The stems of what a proposition is about: its verb phrase minus stopwords, policy verbs and slots."""
    words = [
        t
        for t in tokens(re.sub(r"\{[^}]*\}", " ", prop.verb_phrase))
        if t not in STOPWORDS
    ]
    return tuple(
        dict.fromkeys(
            stem(w) for w in words if w not in POLICY_VERBS and not w.isdigit()
        )
    )


def item_text(item: Mapping[str, object]) -> str:
    return " ".join(
        str(item.get(k) or "") for k in ("title", "snippet", "selftext")
    ).strip()


def phrases(text: str) -> set[str]:
    """The distinct two- and three-word phrases in a text that neither start nor end with a stopword."""
    toks = tokens(text)
    out: set[str] = set()
    for n in (2, 3):
        for i in range(len(toks) - n + 1):
            gram = toks[i : i + n]
            if (
                gram[0] in STOPWORDS
                or gram[-1] in STOPWORDS
                or any(t.isdigit() for t in gram)
            ):
                continue
            out.add(" ".join(gram))
    return out


@dataclass(frozen=True)
class Phrasing:
    phrase: str
    items: int
    absent_from_propositions: bool
    example: str


@dataclass(frozen=True)
class Coverage:
    proposition_slug: str
    verb_phrase: str
    key_words: tuple[str, ...]
    items: int
    share: float | None  # None when there are no on-topic items
    example: str | None


@dataclass(frozen=True)
class FramingReport:
    topic_slug: str
    on_topic_items: int
    phrasings: list[Phrasing] = field(default_factory=list)
    coverage: list[Coverage] = field(default_factory=list)


def on_topic(
    items: Iterable[Mapping[str, object]], keywords: Sequence[str]
) -> list[Mapping[str, object]]:
    """Items whose title or snippet hits one of the topic's curated keywords (the same match meetings use)."""
    pattern = keyword_pattern(keywords)
    if pattern is None:
        return []
    return [it for it in items if pattern.search(item_text(it))]


def framing_report(
    topic_slug: str,
    props: Sequence[Proposition],
    items: Iterable[Mapping[str, object]],
    keywords: Sequence[str],
    *,
    top_n: int = 20,
    min_items: int = 2,
) -> FramingReport:
    """The Leg 1 report for one topic. ``items`` carry ``title`` and ``snippet`` (or ``selftext``)."""
    hits = on_topic(items, keywords)
    texts = [item_text(it) for it in hits]

    our_words = {stem(t) for p in props for t in tokens(p.verb_phrase + " " + p.item)}
    our_words |= {stem(t) for kw in keywords for t in tokens(kw)}

    counts: Counter[str] = Counter()
    first: dict[str, str] = {}
    for text in texts:
        for ph in phrases(text):
            counts[ph] += 1
            first.setdefault(ph, text)
    ranked = sorted(
        (p for p, n in counts.items() if n >= min_items), key=lambda p: (-counts[p], p)
    )[:top_n]
    phrasings = [
        Phrasing(
            phrase=p,
            items=counts[p],
            absent_from_propositions=not any(
                stem(t) in our_words for t in p.split() if t not in STOPWORDS
            ),
            example=first[p],
        )
        for p in ranked
    ]

    coverage = []
    stemmed = [{stem(t) for t in tokens(text)} for text in texts]
    for prop in props:
        kws = key_words(prop)
        matched = [
            i for i, words in enumerate(stemmed) if kws and all(k in words for k in kws)
        ]
        coverage.append(
            Coverage(
                proposition_slug=prop.slug,
                verb_phrase=prop.verb_phrase,
                key_words=kws,
                items=len(matched),
                share=(len(matched) / len(texts)) if texts else None,
                example=texts[matched[0]] if matched else None,
            )
        )
    return FramingReport(topic_slug, len(texts), phrasings, coverage)
