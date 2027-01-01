"""A business's everyday name after "doing business as" stays whole, and people named beside it don't (#5989). Names are made up."""

import pytest

from core_lib.privacy.names import default_redactor


@pytest.mark.parametrize(
    "said",
    [
        "Harbor Lantern LLC doing business as Miss Tea House",
        "Harbor Lantern LLC doing business as Miss Tea House Miss Tea House",
        "Harbor Lantern LLC d/b/a Mister Coffee House",
        "Harbor Lantern LLC dba Uncle Joe's Kitchen",
    ],
)
def test_a_trade_name_is_kept_whole(said: str) -> None:
    assert default_redactor().redact(said) == said


def test_it_is_kept_when_split_over_two_captions() -> None:
    lines = ["West Midtown LLC doing business as Miss", "Tea House, Jane Example, the agent, license requested"]
    assert default_redactor().redact_segments(lines) == [
        "West Midtown LLC doing business as Miss",
        "Tea House, Jane E., the agent, license requested",
    ]


@pytest.mark.parametrize(
    ("said", "served"),
    [
        ("Willow LLC doing business as Miss Tea House. Mary Sample is the agent", "Willow LLC doing business as Miss Tea House. Mary S. is the agent"),
        ("Willow LLC doing business as Miss Tea House Mary Sample is the agent", "Willow LLC doing business as Miss Tea House Mary S. is the agent"),
        ("doing business as John Sample", "doing business as John S."),
        ("My name is John Sample and I run a tea house", "My name is John S. and I run a tea house"),
    ],
)
def test_a_persons_name_is_still_shortened(said: str, served: str) -> None:
    assert default_redactor().redact(said) == served
