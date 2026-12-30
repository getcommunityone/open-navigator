"""Which texts touch a sensitive subject (#5610)."""

import pytest

from core_lib.privacy.sensitive import is_sensitive


@pytest.mark.parametrize(
    "text",
    [
        "She said her asthma got worse", "He has a heart condition", "their mental health", "She uses a wheelchair", "she is disabled",
        "He is a recovering alcoholic", "a 91-year-old resident", "an 8-year-old asked", "She is aged 12", "in her 80s",
        "He was convicted in 2019", "an OWI arrest", "an undocumented neighbor", "She belongs to a mosque", "a deacon at the church",
        "a Black resident", "An African-American mother", "a Hispanic family", "She survived domestic violence", "a sexual assault",
        "He was evicted", "She was homeless",
    ],
)  # fmt: skip
def test_sensitive_subjects(text):
    assert is_sensitive(text)


@pytest.mark.parametrize(
    "text",
    [
        "Asked for a new crosswalk", "Spoke for the rezoning", "", None, "Lives near the park", "a 60-year-old building", "in good faith",
        "The black fence and the white house", "a white paper on roads", "Lived here for 20 years",
    ],
)  # fmt: skip
def test_other_subjects(text):
    assert not is_sensitive(text)


def test_any_of_several_texts_is_enough():
    assert is_sensitive("A neighbor speaks", None, "He has asthma")
    assert is_sensitive("The 60-year-old building made her asthma worse")
