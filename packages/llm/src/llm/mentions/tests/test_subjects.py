"""#3362: parks, venues and events found by code in a turn's text. The issue's first checks, by name."""

from __future__ import annotations

import pytest

from llm.mentions.subjects import SUBJECT_KINDS, subject_key, subject_spans


def _found(text: str) -> set[tuple[str, str]]:
    return {(s.subject_kind, s.text) for s in subject_spans(text)}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Denver
        (
            "The Arts and Venues report covers Red Rocks Amphitheatre this season.",
            ("venue", "Red Rocks Amphitheatre"),
        ),
        # Tuscaloosa
        (
            "So we probably lose about ten thousand a season on Live at the Plaza.",
            ("event", "Live at the Plaza"),
        ),
        (
            "Holidays on the River starts after Thanksgiving.",
            ("event", "Holidays on the River"),
        ),
        (
            "The stage at Government Plaza needs new lighting.",
            ("park", "Government Plaza"),
        ),
        (
            "Concerts at the Mercedes-Benz Amphitheater bring traffic downtown.",
            ("venue", "Mercedes-Benz Amphitheater"),
        ),
        ("Lights at Snow Hinton Park are out again.", ("park", "Snow Hinton Park")),
        (
            "The Druid City Arts Festival asked for a street closure.",
            ("event", "Druid City Arts Festival"),
        ),
        (
            "Sponsorship for the Kentuck Festival of the Arts is on the agenda.",
            ("event", "Kentuck Festival of the Arts"),
        ),
        ("Registration for the Mayor's Cup opens Monday.", ("event", "Mayor's Cup")),
        # Northport
        (
            "The trail from Kentuck Park to River Run Park is finished.",
            ("park", "Kentuck Park"),
        ),
        (
            "The trail from Kentuck Park to River Run Park is finished.",
            ("park", "River Run Park"),
        ),
    ],
)
def test_issue_first_checks(text: str, expected: tuple[str, str]) -> None:
    assert expected in _found(text)


def test_kinds_are_the_contract_values() -> None:
    text = "Live at the Plaza in Government Plaza, then Red Rocks Amphitheatre and the Kentuck Festival of the Arts."
    assert {s.subject_kind for s in subject_spans(text)} <= set(SUBJECT_KINDS)


def test_concert_series_wins_over_the_plaza_inside_it() -> None:
    assert _found("Live at the Government Plaza returns in May.") == {
        ("event", "Live at the Government Plaza")
    }


def test_sentence_start_words_are_trimmed() -> None:
    assert _found("So Jack Warner Park floods every spring.") == {
        ("park", "Jack Warner Park")
    }


@pytest.mark.parametrize(
    "text",
    [
        "The Industrial Park rezoning is next.",
        "A new tenant at the Business Park.",
        "we went to the park on saturday",
        "The park board meets Tuesday.",
    ],
)
def test_not_a_named_park(text: str) -> None:
    assert not [s for s in subject_spans(text) if s.subject_kind == "park"]


def test_subject_key_folds_spelling_variants() -> None:
    assert subject_key("Red Rocks Amphitheatre") == subject_key(
        "the Red Rocks Amphitheater"
    )
    assert subject_key("Mercedes-Benz Amphitheater") == subject_key(
        "Mercedes Benz amphitheatre"
    )
    assert subject_key("Mayor’s Cup") == subject_key("Mayors Cup")
    assert subject_key("Snow Hinton Park") != subject_key("Jack Warner Park")
