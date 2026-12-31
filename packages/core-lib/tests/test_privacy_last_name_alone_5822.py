"""A case number is never cut like a name, and a last name used alone after the full name is shortened too (#5822).

Every name here is made up.
"""

import pytest

from core_lib.privacy import default_redactor
from core_lib.privacy.names import official_name_key

R = default_redactor()


@pytest.mark.parametrize(
    "text",
    [
        "No public speakers or written comments were recorded for ZBA-113-26, ZBA-116-26, or ZBA-117-26.",
        "The board heard ZBA-113-26, ZBA-116-26 and ZBA-117-26.",
        "Continued: BZA-13-26, BZA-14-26.",
        "ZBA 12-26, SUP-14-26 and PC-9-26 were continued.",
    ],
)
def test_a_list_of_case_numbers_is_served_unchanged(text):
    assert R.redact(text) == text


def test_the_applicant_after_a_case_number_is_still_shortened():
    assert R.redact("ZBA-113-26, Carrie Quenby: variance approved.") == "ZBA-113-26, Carrie Q.: variance approved."


def test_a_last_name_used_alone_later_is_shortened():
    out = R.redact(
        "ZBA-113-26: Carrie Quenby sought a special exception for a short-term rental. Quenby accepted the staff "
        "recommendation. The board asked Quenby about parking, and Quenby's agent answered."
    )
    assert "Quenby" not in out
    assert "Q. accepted the staff recommendation" in out
    assert "Q.'s agent answered" in out


def test_a_business_street_or_place_with_the_same_word_is_kept():
    out = R.redact(
        "ZBA-116-26: Chad Quenby sought a special exception for a repair shop. Quenby Automotive would be a second shop, while the "
        "Quenby Road store stays open. Mount Quenby is nearby."
    )
    assert "Chad Q. sought" in out
    assert "Quenby Automotive" in out
    assert "Quenby Road" in out
    assert "Mount Quenby" in out


def test_an_official_with_the_same_last_name_is_kept():
    officials = [official_name_key("Dana Quenby")]
    out = R.redact("ZBA 12-26: Carrie Quenby asked for a fence. Quenby moved to approve it.", official_names=officials)
    assert "Carrie Q. asked" in out
    assert "Quenby moved to approve" in out


def test_a_last_name_that_is_an_ordinary_word_is_shortened_only_where_a_person_acts():
    out = R.redact("ZBA 12-26: Mary Hall asked for a fence. Hall said the yard is small. The meeting was in the Hall.")
    assert "Mary H. asked" in out
    assert "H. said the yard is small" in out
    assert out.endswith("in the Hall.")


def test_a_school_board_text_masks_the_last_name_alone():
    out = R.redact("Carrie Quenby of 12 Example Street spoke about buses. Quenby asked for a later start.", school=True)
    assert "Quenby" not in out


def test_a_member_whose_name_is_not_on_our_roll_keeps_the_vote():
    # An incomplete roll of officials must not cost a member's recorded vote.
    out = R.redact("Dana Quenby moved to approve. The motion passed 3-2 (Quenby and Zorblat opposed).")
    assert "(Quenby and Zorblat opposed)" in out
    out = R.redact("Dana Quenby of 12 Example Street spoke. Councilmember Quenby answered. Quenby opposed the motion.")
    assert "Quenby opposed the motion" in out


def test_a_speaker_named_with_a_home_is_shortened_later():
    out = R.redact("Rebecca Quenby of 26 Example Street urged denial. Quenby also cited parking.")
    assert "Quenby" not in out
