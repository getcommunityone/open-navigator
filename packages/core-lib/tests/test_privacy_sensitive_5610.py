"""Sensitive details are never tied to a private person (#5610). Every person here is made up."""
import pytest

from core_lib.privacy.sensitive import is_sensitive, without_names


@pytest.mark.parametrize(
    "text",
    ["She said her asthma got worse", "a 91-year-old resident", "He uses a wheelchair", "their mental health", "she is disabled",
     "He was convicted in 2019", "an undocumented neighbor", "She belongs to a mosque", "He was evicted", "in her 80s"],
)
def test_sensitive_subjects(text):
    assert is_sensitive(text)


@pytest.mark.parametrize("text", ["Asked for a new crosswalk", "Spoke for the rezoning", "", None, "Lives near the park"])
def test_other_subjects(text):
    assert not is_sensitive(text)


def test_shortened_names_become_a_resident():
    assert without_names("Karen W. said her asthma got worse.") == "A resident said her asthma got worse."
    assert without_names("The board heard Mr. W. and Mary-Ann W.'s letter.") == "The board heard a resident and a resident's letter."


def test_an_officials_full_name_stays():
    assert without_names("Mayor Dana Whitfield thanked Karen W.") == "Mayor Dana Whitfield thanked a resident"


def test_words_that_only_look_like_a_shortened_name_stay():
    assert without_names("They chose Plan B. The U.S. rules in Washington D.C. apply.") == (
        "They chose Plan B. The U.S. rules in Washington D.C. apply."
    )


def test_more_names_can_be_given():
    assert without_names("Whitfield, who is deaf, spoke. karen", ["karen", "whitfield"]) == "A resident, who is deaf, spoke. karen"
