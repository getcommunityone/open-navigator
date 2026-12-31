"""What is on an agenda, by rules (#5814). Every agenda, name and address here is made up."""

from __future__ import annotations

import pytest
from scrapers.platforms.agenda_items import MAX_CHARS, agenda_items, split_items, tidy

NUMBERED = """CITY OF TESTVILLE
REGULAR MEETING AGENDA

1.
CALL TO ORDER

2.
APPROVAL OF MINUTES of the regular meeting

3. Public hearing on an ordinance to rezone 12 acres near the airport from
agricultural to light industrial use.

4. Discuss and take action regarding the approval of the award of bid for plastic garbage
bags.

5. Public Comments

6. Executive Session to discuss the lease of real property

7. ADJOURNMENT
"""


def test_the_items_a_neighbour_would_look_for_in_the_agendas_words():
    assert agenda_items(NUMBERED) == [
        "Public hearing on an ordinance to rezone 12 acres near the airport from agricultural to light industrial use",
        "Award of bid for plastic garbage bags",
    ]


def test_an_item_runs_over_its_lines_and_a_number_may_stand_alone():
    assert (True, "CALL TO ORDER") in split_items(NUMBERED)
    assert any(n and i.endswith("light industrial use.") for n, i in split_items(NUMBERED))


@pytest.mark.parametrize("line", [
    "1. Roll Call and Pledge of Allegiance",
    "1. Approval of the minutes of the November zoning meeting",
    "1. Appointment of a member to the Zoning Commission for a new term",
    "1. Resolution approving the resignation of the parks director",
    "1. Payment of claims under the construction contract",
    "1. Student expulsion hearing under board policy",
    "1. Contract Review Committee",
    "1. Ordinance No. 2026-14",
    "1. 2026-11-30 Improvement Agreement.PDF",
    "1. The chair reported that the zoning ordinance was sent back to staff",
    "Members of the public may speak on any zoning ordinance on this agenda",
    "",
])
def test_routine_business_notices_and_bare_headings_are_no_items(line):
    assert agenda_items(line) == []


@pytest.mark.parametrize("line", [
    "1. Public hearing on application by Dana Quillfeather for a variance",
    "1. PUBLIC HEARING ON APPLICATION BY MARGARET JOHNSON FOR A VARIANCE",
    "1. Variance request for the home at 412 Maple Street to build a fence",
    "1. Policy on giving students medication for epilepsy, second reading",
])
def test_a_private_name_a_home_address_or_a_health_matter_leaves_the_item_out(line):
    assert agenda_items(line) == []


def test_no_part_of_a_private_item_is_kept_when_the_agenda_has_others():
    got = agenda_items("1. Variance request by Dana Quillfeather\n2. Resolution to join the regional water agreement\n")
    assert got == ["Resolution to join the regional water agreement"]


def test_a_website_menu_is_not_an_agenda():
    menu = "Skip to main content\nHome\nZoning Board of Appeals\nComprehensive Plan Part One\nBudget workshop calendar page\n"
    assert agenda_items(menu) == []


def test_three_at_most_the_weightiest_in_the_agendas_order():
    text = "\n".join([
        "1. Purchase of two trucks for the street division",
        "2. Resolution to accept a grant award for the library roof",
        "3. Ordinance to amend the sign code downtown",
        "4. Moratorium on new data centers for six months",
        "5. Public hearing on the subdivision plan by the lake",
    ])
    assert agenda_items(text) == [
        "Ordinance to amend the sign code downtown",
        "Moratorium on new data centers for six months",
        "Public hearing on the subdivision plan by the lake",
    ]


def test_capitals_become_title_case_and_short_forms_stay():
    assert tidy("CONSIDERATION OF AN ORDINANCE TO CREATE A TIF DISTRICT AT THE OLD MILL") == "Ordinance to Create a TIF District at the Old Mill"


def test_a_long_item_is_cut_at_a_word_and_says_so():
    said = tidy("Resolution to approve a contract for " + "resurfacing roads and " * 20)
    assert len(said) <= MAX_CHARS and said.endswith("…")


def test_the_word_ordinance_keeps_its_first_letters():
    assert tidy("ORDINANCE AMENDING THE SIGN CODE DOWNTOWN").startswith("Ordinance")


def test_the_same_item_listed_twice_shows_once():
    assert len(agenda_items("1. Ordinance to amend the sign code\n2. ORDINANCE TO AMEND THE SIGN CODE\n")) == 1


def test_no_text_no_items():
    assert agenda_items(None) == []


@pytest.mark.parametrize("item", [
    "Scott and Laura Example - Special use permit for a guest house on Mill Road",
    "Variance to reduce the front setback on Lot 12 of Mill Acres",
    "Application from Rameshwar Example for a partial replat of the Mill Addition subdivision",
    "Public hearing on a conditional use permit filed by Todd Example",
    "Resolution relating to the appeal of Belinda Example for property damage",
    "Applicant/Owner: William & Melissa Example public hearing on a rezoning",
])
def test_one_persons_case_is_left_out(item):
    """The person asking is named in ways no filter can tell from a firm, so the whole item stays off the card."""
    assert agenda_items(f"1. {item}\n2. Ordinance to amend the sign code downtown\n") == ["Ordinance to amend the sign code downtown"]


@pytest.mark.parametrize("item, said", [
    ("25 - 407 Consideration of a service agreement for radios", "Service agreement for radios"),
    ("260974 Resolution authorizing the county housing plan for 2027", "Resolution authorizing the county housing plan for 2027"),
    ("26-1316 Resolution approving the 2027 paving budget", "Resolution approving the 2027 paving budget"),
    ("191 PH-Lease Agreement for the county airport", "Lease Agreement for the county airport"),
    ("Discuss and/or take action to accept the county waste policy for 2027", "Accept the county waste policy for 2027"),
    (": Underground easement agreement with the power company", "Underground easement agreement with the power company"),
    ("202601587 ORDINANCE submitted by Jane Q. Roe, City Manager, on 5/20/2026, authorizing the paving contract",
     "ORDINANCE authorizing the paving contract"),
    ("2027 Budget presentation and proposal", "2027 Budget presentation and proposal"),
    ("2026-2027 Budget amendment for the parks", "2026-2027 Budget amendment for the parks"),
    ("30-day extension to the storefront improvement contract", "30-day extension to the storefront improvement contract"),
    ("2 bridge repair contracts on Mill Road", "2 bridge repair contracts on Mill Road"),
])
def test_file_numbers_and_the_clerks_notes_come_off(item, said):
    assert agenda_items(f"1. {item}\n") == [said]
