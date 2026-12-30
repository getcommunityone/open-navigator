"""#5684: a resident's house number on a street said without its street word ("Jane Doe of 12 Example Hollow").

Every name and street here is made up.
"""

import pytest

from core_lib.privacy.names import ADDRESS_MASK as GONE
from core_lib.privacy.names import default_redactor


def shown(text: str, **kw) -> str:
    return default_redactor().redact(text, **kw)


@pytest.mark.parametrize(
    ("said", "served"),
    [
        ("Jane Doe of 12 Example Hollow urged denial.", f"Jane D. of {GONE} urged denial."),
        ("Jane Doe, of 12 Exampleside, asked for lights.", f"Jane D., of {GONE}, asked for lights."),
        ("Mary Doe from 12 The Example spoke.", f"Mary D. from {GONE} spoke."),
        ("Mary Doe of 13550 South 1300 West opposed it.", f"Mary D. of {GONE} opposed it."),
        ("Jane D. of 12 Example Oaks spoke.", f"Jane D. of {GONE} spoke."),
        # A number that could be a year is still a house after a person's name.
        ("Mary Doe of 2015 Oakexample objected.", f"Mary D. of {GONE} objected."),
    ],
)
def test_a_number_and_a_name_after_a_person_is_a_home(said, served):
    assert shown(said) == served


def test_the_other_numbers_on_that_street_go_too():
    said = "Jane Doe of 12 The Example urged denial. Staff showed 14 The Example and 16 the example."
    assert shown(said) == f"Jane D. of {GONE} urged denial. Staff showed {GONE} and {GONE}."


def test_a_business_on_a_street_with_a_street_word_keeps_its_address():
    said = "Jane Doe of 12 South Example Street spoke. The restaurant at 1421 South Example Street reopened."
    assert shown(said) == f"Jane D. of {GONE} spoke. The restaurant at 1421 South Example Street reopened."


def test_a_direction_alone_is_no_street_name():
    said = "Jane Doe of 712 SW 2nd spoke. The store at 802 SW 9th Street reopened."
    assert shown(said) == f"Jane D. of {GONE} spoke. The store at 802 SW 9th Street reopened."


@pytest.mark.parametrize("street", ["12 The Example", "45 Elm Street"])
def test_a_name_right_before_a_home_is_shortened_when_we_dont_know_the_first_name(street):
    said = f"Jane Doe of 14 The Example spoke. Zorblat Quill of {street} agreed."
    assert shown(said) == f"Jane D. of {GONE} spoke. Zorblat Q. of {GONE} agreed."


@pytest.mark.parametrize(
    "said",
    [
        "Jane D. of 12 Example LLC spoke.",
        "Jane D. of 12 Hospitality asked.",
        "National Coalition of 100 Example Women",
        "Purchase of 12 Example Trucks",
        "Rezoning of 328 Example Park",
        "Hours: Saturday from 9 AM",
        "John D. at 7 PM called it to order.",
        "Vice Chair of 916 Inc spoke.",
        "Jane D. of 5K Events presented the race.",
        "Jane D. of 2026 Presentation: the budget",
    ],
)
def test_companies_groups_counts_and_times_stay(said):
    assert shown(said) == said


def test_the_words_before_a_removed_address_stay_when_they_name_no_one():
    assert shown("Final Approval of 45 Elm Street demolition") == f"Final Approval of {GONE} demolition"
    assert shown("Zoning Appeal of 45 Elm Street fence") == f"Zoning Appeal of {GONE} fence"


def test_an_official_keeps_the_name_and_loses_the_address():
    said = "Zorblat Quill of 12 Elm Street spoke."
    assert shown(said, official_names=["zorblat quill"]) == f"Zorblat Quill of {GONE} spoke."


def test_a_records_other_fields_learn_of_it():
    assert default_redactor().removed_addresses("Jane Doe of 12 Example Hollow urged denial.") == ["12 Example Hollow"]
