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
    "Rezoning of Lot 4 on Mill Road by Rameshwar Example",
    "Resolution to sign an easement agreement between the city and Mark and Steffanya Example",
    "Contract with Laura and Rameshwar Example for the mill lot",
    "Confirmation of Karalynne Example as a regular police officer",
    "Ordinance ordering demolition of a structure on Mill Road",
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
    ("Consideration of and action on an ordinance for the sign code downtown", "Ordinance for the sign code downtown"),
    (": Underground cable agreement with the power company", "Underground cable agreement with the power company"),
    ("202601587 ORDINANCE submitted by Jane Q. Roe, City Manager, on 5/20/2026, authorizing the paving contract",
     "ORDINANCE authorizing the paving contract"),
    ("RESOLUTION NO. 2026-12, A RESOLUTION ADOPTING THE PAVING BUDGET", "Resolution Adopting the Paving Budget"),
    ("Ordinance No. 26-77 amending the building code fees", "Ordinance No. 26-77 amending the building code fees"),
    ("Agreement for the 2026 shelter grant program (OCA-26-1664). P17", "Agreement for the 2026 shelter grant program"),
    ("2027 Budget presentation and proposal", "2027 Budget presentation and proposal"),
    ("2026-2027 Budget amendment for the parks", "2026-2027 Budget amendment for the parks"),
    ("30-day extension to the storefront improvement contract", "30-day extension to the storefront improvement contract"),
    ("2 bridge repair contracts on Mill Road", "2 bridge repair contracts on Mill Road"),
])
def test_file_numbers_and_the_clerks_notes_come_off(item, said):
    assert agenda_items(f"1. {item}\n") == [said]


@pytest.mark.parametrize("item", [
    "Description 2023-24 2024-25 2025-26 2026-27 annual budget 660,000",
    "Make a recommendation to the council on the following zoning cases",
    "Cybersecurity contracts to protect a critical facility [Tex. Gov't Code 551.089]",
])
def test_a_table_row_or_a_notice_is_not_an_item(item):
    assert agenda_items(f"1. {item}\n") == []


def test_an_ending_that_is_not_a_name_stays():
    assert agenda_items("1. Ordinance to amend the sign code - First Reading\n") == ["Ordinance to amend the sign code - First Reading"]


def test_a_packets_agenda_comes_before_the_papers_behind_it():
    packet = "\n".join([
        "1. Sunsetting remote work at city hall - Steve Example",
        "2. Consideration of parking times on Mill Road - Steve Example, City Manager",
        "3. Review of the formal agenda",
        "",
        "RESOLUTION NO. 2026-",
        "A RESOLUTION ESTABLISHING AN IN-PERSON WORK POLICY",
        "WHEREAS, the council recognizes that a contract for services is needed;",
        "4. Ordinance to amend the sign code downtown",
    ])
    assert agenda_items(packet)[:2] == ["Sunsetting remote work at city hall", "Parking times on Mill Road"]
    assert "Ordinance to amend the sign code downtown" not in agenda_items(packet)


@pytest.mark.parametrize("item", [
    "Requested an ordinance establishing the parking time limit be added to the formal agenda",
    "The residents suggested that the council amend the estate ordinance to include road acreage",
    "Board of Zoning Adjustment (December 21, 2026)",
    "ZONING DISTRICT: Residence A District",
])
def test_minutes_and_form_fields_are_not_items(item):
    assert agenda_items(f"1. {item}\n") == []


def test_an_everyday_matter_needs_its_own_number():
    assert agenda_items("1. New crosswalk at the Mill Road school\n") == ["New crosswalk at the Mill Road school"]
    assert agenda_items("Parks and streets of our lovely town\n") == []


@pytest.mark.parametrize("line", [
    "1. Next Regular Parks Advisory Board Meeting: Wednesday, February 3, 2027 | 6:30",
    "1. Current Zoning: Mill Creek PUD",
    "1. DETAILED DESCRIPTION OF REQUEST (Check all requests that apply to the zoning case)",
    "1. Upcoming zoning code text amendments",
    "1. Introducing amendments to the following ordinance chapters",
    "1. Name of subdivision or development",
    "1. Zoning Board of Appeals - Town of Testville",
    "1. Zoning Board Matters",
    "1. Discuss Budget Schedule",
    "1. Ordinance Granting Rezone",
    "1. Cemetery Management Software",
    "1. Commission shall hold advertised public hearings on all proposed ordinances",
    "1. Promote the creation of affordable rental housing for smaller households",
    "1. Resolution of the City of Testville",
    "1. Ordinance amending the authorized strength by abolishing two",
    "1. Audible noise from cellphones or other electronic devices",
    "1. RESOLUTION #254 RE: Encumber 2026 Funds",
])
def test_labels_headings_and_next_meeting_lines_are_no_items_5889(line):
    assert agenda_items(line) == []


@pytest.mark.parametrize("line", [
    "1. Recycling Coordinator: Ahtziri Example",
    "1. Rory Example Consultant Contract for the water plant",
    "1. Cynthia and Sharon - research ordinances for sidewalk maintenance",
    "1. Example, Jay & Ellen/Mill Land Surveying, Minor Subdivision Plat on Mill Road",
    "1. Agreement for the mill lot to be signed by City Administrator Rameshwar Example",
    "1. Pruning of the tree in front of the Mill Library Jane",
    "1. Ordinance to rezone the property at 38 Garland Drive from R-3 to R-1",
])
def test_a_persons_name_or_a_house_number_leaves_the_item_out_5889(line):
    assert agenda_items(line) == []


def test_who_presents_an_item_comes_off_it_5889():
    got = agenda_items("1. Resolution to adopt the county paving calendar rules (Presenter: Dariana Example, City Clerk)\n")
    assert got == ["Resolution to adopt the county paving calendar rules"]


def test_only_what_stands_between_the_call_to_order_and_the_end_is_the_agenda_5889():
    text = "\n".join([
        "1. Ordinance on parking at the old mill, heard by this board every first week",
        "CALL TO ORDER",
        "2. Ordinance to amend the sign code downtown",
        "3. ADJOURNMENT",
        "4. Ordinance to amend the tree code uptown",
    ])
    assert agenda_items(text) == ["Ordinance to amend the sign code downtown"]


def test_a_zoning_code_filed_as_an_agenda_gives_nothing_5889():
    code = "TESTVILLE ZONING CODE\n" + "1. Ordinance to amend the sign code downtown\n\n" + "Lots face the street.\n" * 600
    assert agenda_items(code) == []
    assert agenda_items("ROLL CALL\n" + code) == ["Ordinance to amend the sign code downtown"]


def test_a_name_in_an_aside_cut_in_half_is_left_off_5889():
    said = tidy("Ordinance amending the utility tax code for the water, sewer and power lines of the old mill quarter and the new one by the lake (Example/Sample and others)")
    assert said.endswith("…") and "Example" not in said


@pytest.mark.parametrize("line", [
    "1. Renewal of a part-time agreement for Donnalee Roewood - Personal Property Appraiser",
    "1. Revised Purchasing Policy - Purchasing Manager, Taralynne Roewood",
    "1. Notice of a contract at the mill – Mico Roewood – Construct new commercial building",
    "1. RENEWAL OF A PART-TIME AGREEMENT FOR DONNALEE ROEWOOD",
])
def test_a_name_no_list_of_first_names_holds_leaves_the_item_out_5889(line):
    assert agenda_items(line) == []


@pytest.mark.parametrize("line", [
    "1. Proposal for a weather station in the park (Greg)",
    "1. Proposal for a weather station in the park (Roewood)",
])
def test_the_name_in_brackets_at_the_end_comes_off_5889(line):
    assert agenda_items(line) == ["Proposal for a weather station in the park"]


@pytest.mark.parametrize("line", [
    # "business" here is the meeting's own, and says nothing about what stands at the address.
    "1. 12 Mill Street-Request for Certificate of Compliance-DEP file #224 All business not reasonably anticipated to be discussed",
    "1. 12 Mill Street - Certificate of Compliance for the drainage work, sent to the county by the engineers of the state office",
    "1. Conditional use agreement for 221 South Mill",
])
def test_words_far_from_a_house_number_dont_make_it_a_business_5889(line):
    assert agenda_items(line) == []


def test_a_business_at_its_address_stays_5889():
    got = agenda_items("1. Conditional use for a restaurant at 4400 Mill Road, first reading\n")
    assert got == ["Conditional use for a restaurant at 4400 Mill Road, first reading"]


@pytest.mark.parametrize("line", [
    "1. Opposing two-way traffic helps to control speed on the roadway",
    "1. Thick black line shows the growth boundary around the mill road",
    "1. Ordinance First Readings",
    "1. Budget Adjustment Resolution",
    "1. Site Plan Modification",
    "1. Public Hearing and Action Thereon",
    "1. Public Hearing – Zoning Map Amendment – 900",
    "1. Fund 440 (Tax Abatement for the old mill) - $0",
    "1. Site Location: 8409 zoning lot by the mill",
    "1. Approve Annexation Request 391-26 for land containing",
    "1. Besides zoning, it also allows for the creation of tax increment districts",
    "1. LVotion to approve the edits to the library policy",
    "1. Agreement with Roewood",
    "1. Affordable Housing Trust",
    "1. Conditional uses require review and final approval by the council after the commission",
    "1. Waive full reading and introduce by title only Ordinance No. 391 on the sign code",
    "1. Short-term rental regulations and proposing the addition of Chapter",
    "1. Ordinance No. . an Ordinance of the City Council of the City of Testville, Mill County, Florida, Amending the Code of Ordinances of the City of Testville to Reflect the changes made by the state in 2026",
    "1. Ordinance of the Borough of Testville, Mill County, Pennsylvania, to Amend Chapter 27 of the Code of Ordinances of the Borough of Testville",
])
def test_sentences_broken_lines_and_bare_titles_are_no_items_5889(line):
    assert agenda_items(line) == []


def test_a_short_form_in_brackets_keeps_its_capitals_5889():
    assert tidy("RESOLUTION TO JOIN THE UTILITY SERVICE AUTHORITY (USA) WATER PLAN") == "Resolution to Join the Utility Service Authority (USA) Water Plan"
    assert "(LSA)" in tidy("RESOLUTION TO ACCEPT THE LOCAL SHARE ACCOUNT (LSA) GRANT")


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        (  # two spaces in the address, as the city typed it
            "5. Case P-27-02:  Consideration of an amended development plan for the townhome\nproject approved on July 6, 2026 (P-26-09) zoned Res-F. – 3793  Example Drive",
            "Amended development plan for the townhome project approved on July 6, 2026 zoned Res-F",
        ),
        ("5. Request to rezone two lots located at 12 Example Street, Owner Name", "Request to rezone two lots"),
        ("5. Ordinance for a Short-Term Rental in an area zoned Retail. The physical address is 204 E. Example Street", "Ordinance for a Short-Term Rental in an area zoned Retail"),
        ("5. Rezoning application to rezone a parcel of land currently addressed 88 Example Road", None),  # breaks off without it
        ("5. 88 Example Road, rezoning to residential", None),  # opens with it
        ("5. Special Use Permit for an accessory dwelling on Lot 15, Block 2, Example Heights Subdivision, 9 Example Road", None),  # the lot is the house
        ("5. Rezone to residential for a new lot on Mill Road; Example, et al. - 9 Example Road", None),  # an owner's last name
        ("5. Ordinance to annex approximately 0.82 acre of real property at 9 Example Road", None),
        ("5. Site plan for a parking lot replacement. Location: 9 Example Road", "Site plan for a parking lot replacement"),
    ],
)
def test_a_home_address_goes_and_the_request_stays_5889(line: str, shown: str | None) -> None:
    items = agenda_items(f"AGENDA\n1. Call to Order\n{line}\n6. Next Meeting: February 1\n7. Adjournment")
    assert items == ([shown] if shown else [])
    assert "Example" not in " ".join(items)


def test_a_long_item_is_not_cut_in_the_middle_of_an_address_5889() -> None:
    long = "Ordinance on the amended development plan for the townhome project that the commission approved on July 6, 2026 for the owners at 3793  Example  Drive"
    assert "3793" not in " ".join(agenda_items(f"AGENDA\n1. Call to Order\n2. {long}\n3. Adjournment"))


@pytest.mark.parametrize("who", ["by Susan Park, an agent for Example Holdings", "by Susan Park to the board", "by Example Person, attorney for the owners"])
def test_a_last_name_that_is_also_a_place_is_a_name_after_by_5889(who: str) -> None:
    assert agenda_items(f"AGENDA\n1. Call to Order\n2. Submission of Application for Major Subdivision - Final Review {who}\n3. Adjournment") == []
    assert agenda_items("AGENDA\n1. Call to Order\n2. Contract for parking lot paving by Susan Park Road\n3. Adjournment") == []  # left out rather than guessed
