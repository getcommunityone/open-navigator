"""llm.typesafe.external_framing (#2107): Leg 1 vocabulary and coverage, no model. Items are written for the test."""

from __future__ import annotations

from llm.typesafe import external_framing as ef
from llm.typesafe.propositions import Proposition


def _prop(slug: str, verb: str, item: str = "item") -> Proposition:
    return Proposition(
        slug=slug,
        topic_slug="t",
        topic_id=1,
        verb_phrase=verb,
        item=item,
        excludes="",
        notes="",
        outcome_labels=(),
        kind="adopt",
    )


PROPS = (
    _prop("t.p1-allow", "allow new short-term rentals", "rental"),
    _prop("t.p2-cap", "cap the number of short-term rental permits", "permit"),
)
KEYWORDS = ["short-term rental", "short term rental"]
ITEMS = [
    {
        "title": "Council weighs short-term rental permits",
        "snippet": "A cap on the number of permits is proposed.",
    },
    {
        "title": "Neighbors complain about party houses",
        "snippet": "Short-term rentals bring party houses, they say.",
    },
    {
        "title": "Party houses and short-term rentals debated again",
        "snippet": "Residents want party houses banned.",
    },
    {"title": "Library hours extended", "snippet": "Nothing about rentals at all."},
]


def test_only_on_topic_items_are_read():
    report = ef.framing_report("t", PROPS, ITEMS, KEYWORDS)
    assert report.on_topic_items == 3


def test_frequent_phrasing_missing_from_propositions_is_flagged():
    report = ef.framing_report("t", PROPS, ITEMS, KEYWORDS)
    by = {p.phrase: p for p in report.phrasings}
    assert by["party houses"].items == 2
    assert by["party houses"].absent_from_propositions is True
    assert "party houses" in by["party houses"].example.lower()
    # A phrase our propositions already use is not flagged.
    assert by["short-term rentals"].absent_from_propositions is False


def test_coverage_counts_items_naming_every_key_word():
    report = ef.framing_report("t", PROPS, ITEMS, KEYWORDS)
    cov = {c.proposition_slug: c for c in report.coverage}
    assert cov["t.p1-allow"].key_words == ("short-term", "rental")
    assert cov["t.p2-cap"].key_words == (
        "cap",
        "numb",
        "short-term",
        "rental",
        "permit",
    )
    assert cov["t.p1-allow"].items == 3
    assert (
        cov["t.p2-cap"].items == 1
    )  # only the first item names a cap, a number and permits
    assert cov["t.p2-cap"].share == 1 / 3
    assert "cap" in cov["t.p2-cap"].example.lower()


def test_no_on_topic_items_gives_no_share():
    report = ef.framing_report("t", PROPS, ITEMS[3:], KEYWORDS)
    assert report.on_topic_items == 0
    assert all(c.share is None and c.example is None for c in report.coverage)
    assert report.phrasings == []


def test_key_words_drop_policy_verbs_stopwords_and_slots():
    assert ef.key_words(_prop("x", "approve the proposed location for {item}")) == (
        "propos",
        "location",
    )


def test_phrases_skip_stopword_edges_and_numbers():
    ph = ef.phrases("The city of Sampleton approved 12 new permits")
    assert "city of sampleton" in ph
    assert "the city" not in ph
    assert not any("12" in p for p in ph)


def test_stem():
    assert ef.stem("rentals") == "rental"
    assert ef.stem("permits") == "permit"
    assert ef.stem("houses") == "hous" == ef.stem("housed")
