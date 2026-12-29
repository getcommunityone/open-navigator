"""Names that look like ordinary words, and applicants after a case number (#5570). Every person here is made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.names import default_redactor, official_keys
from core_lib.privacy.ordinary_words import (
    SURNAMES_TOO,
    choose,
    count_words,
    is_ordinary,
    ordinary_words,
    render,
)

REDACT = default_redactor().redact


@pytest.mark.parametrize(
    ("text", "served"),
    [
        # A first name on our list that ends like an ordinary word.
        ("Kelly Quenby spoke against the item.", "Kelly Q. spoke against the item."),
        ("Emily Quenby, Jared Quenby and Fred Quenby asked.", "Emily Q., Jared Q. and Fred Q. asked."),
        ("Public comment from Ahmed Quenby", "Public comment from Ahmed Q."),
        ("my name is kelly quenby and i live here", "my name is Kelly Q. and i live here"),
        # A surname that does.
        ("Marlo Fleming spoke against the item.", "Marlo F. spoke against the item."),
        ("Marlo Reilly and Marlo Harkness asked.", "Marlo R. and Marlo H. asked."),
        ("my name is marlo fleming and i live here", "my name is Marlo F. and i live here"),
        ("Mr. Fleming and Ms. Reed asked.", "Mr. F. and Ms. R. asked."),
        ("Marlo Quenby-Reed spoke.", "Marlo Q. spoke."),
        ("Marlo Early asked about the fence.", "Marlo E. asked about the fence."),
        # A first name that is a word as well.
        ("Mark Quenby asked about parking.", "Mark Q. asked about parking."),
        ("Bill Quenby asked about parking.", "Bill Q. asked about parking."),
        ("Testimony - **Joy Quenby** (resident)", "Testimony - **Joy Q.** (resident)"),
        ("Resolution honoring Rose Quenby", "Resolution honoring Rose Q."),
        ("Director Bill Quenby presented the plan.", "Director Bill Quenby presented the plan."),  # in a public role
        ("Architect Grant Quenby presented the plan.", "Architect Grant Q. presented the plan."),
    ],
)
def test_a_name_that_looks_like_a_word_is_shortened(text: str, served: str) -> None:
    assert REDACT(text) == served


@pytest.mark.parametrize(
    ("text", "served"),
    [
        ("ZBA 12-26, Urban Quenby: variance for a wall", "ZBA 12-26, Urban Q.: variance for a wall"),
        ("ZBA-12-26 Sterling Quenby Jr.: short-term rental", "ZBA-12-26 Sterling Q. Jr.: short-term rental"),
        ("BZA 12-26 Will Quenby special exception", "BZA 12-26 Will Q. special exception"),
        ("ZBA 12-26 Quenby daycare driveway variance", "ZBA 12-26 Q. daycare driveway variance"),
        ("BZA 12-26 Quenby setbacks approved separately", "BZA 12-26 Q. setbacks approved separately"),
        ("ZBA 12-26 Marlo nonconforming structure variance", "ZBA 12-26 M. nonconforming structure variance"),
        ("ZBA 12-26 Marlo and Emily Quenby: home office", "ZBA 12-26 Marlo and Emily Q.: home office"),
    ],
)
def test_the_applicant_after_a_case_number_is_shortened(text: str, served: str) -> None:
    assert REDACT(text) == served


@pytest.mark.parametrize(
    "text",
    [
        "ZBA 12-26 Fence variance at the corner lot",
        "ZBA 12-26 Short-term rental special exception",
        "ZBA 12-26 Quenby Homes LLC: sign variance",
        "BZA 12-26 Quenby tree service: business use approved",
        "Case 12-0164: Well-being Check Complaint",
        "ZBA 12-26 continued to January",
    ],
)
def test_a_company_or_a_matter_after_a_case_number_stays(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    [
        # Places whose first word is a first name.
        "Holly Springs approved the budget", "Beverly Hills adopted the plan", "Sandy Springs adopted the plan",
        "Houses in Hillman Gardens", "Ruby Hill residents asked", "Home occupation at Kelly Ridge",
        # A place's name before an ordinary word in capitals.
        "Austin Planning Commission met", "Austin Zoning Approved", "Charlotte Approved the budget",
        "Madison Housing Plan", "Jackson Parking Update", "Austin Monthly report",
        # Words that are first names too.
        "Grant Agreement Approved", "House Bill Tabled", "House Bill Quenby", "The Bill Passed", "Farm Bill Reauthorization",
        "Public Art Tacoma", "Art Deco post office", "Rose Garden at Main Street", "Hope Hammock Phase II",
        "Red Wing rail crossing", "St. Paul Lutheran", "Sally Beauty store", "Fred Meyer store",
        # Captions: a lone first name, then an ordinary word.
        "my name is kelly speaking tonight", "my name is mark and i am a planning student",
        # Martin Luther King.
        "Martin Luther King Jr. Day", "Dr. King's dream",
    ],
)
def test_what_only_looks_like_such_a_name_is_left_alone(text: str) -> None:
    assert REDACT(text) == text


def test_an_official_keeps_such_a_name_in_the_possessive_too() -> None:
    keys = official_keys(["Kelly Fleming", "Mark Quenby"])
    for text in ("Kelly Fleming moved to approve.", "Mark Quenby's motion passed."):
        assert REDACT(text, official_names=keys) == text


def test_a_school_board_masks_such_a_name_whole() -> None:
    assert REDACT("Emily Fleming asked.", school=True) == "[name] asked."
    assert REDACT("ZBA 12-26 Quenby driveway", school=True) == "ZBA 12-26 [name] driveway"


def test_an_alley_is_a_street() -> None:
    assert REDACT("Demolition of structure at 41 19th Alley") == "Demolition of structure at (address removed)"


def test_the_stored_words_hold_words_and_not_names() -> None:
    words = ordinary_words()
    assert len(words) > 10_000
    assert {"planning", "approved", "monthly", "hearing"} <= words
    assert not words & {"kelly", "emily", "jared", "fred", "fleming", "reilly", "king", "johnson"}
    assert not words & SURNAMES_TOO
    assert is_ordinary("re-sanding") and is_ordinary("drive-thru") and not is_ordinary("quenby-reed")


def test_a_word_is_kept_when_it_is_a_word_more_often_than_a_surname() -> None:
    seen = count_words(["the planning staff", "planning for a king", "planning, see a.planning@example.gov", "a king", "a king"])
    assert seen["planning"] == 3  # once a text, and not inside an email address
    assert choose(seen, {"king": 40}) == ["planning"]
    assert "planning" in render(["planning"])
