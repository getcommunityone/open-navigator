"""#1468: private residents' full names in served meeting text become "First L.", home addresses "[address]".

The excerpts are shaped like the real ones (caption windows, ts_headline output with <mark>), with invented people.
"""

from __future__ import annotations

import time

import pytest

from core_lib.privacy import (
    ADDRESS_MASK,
    NameRedactor,
    default_redactor,
    mask_addresses,
    official_name_key,
    place_key,
    redact_person_names,
    shorten_full_name,
)

R = NameRedactor(public_figures=frozenset({"trump", "donald trump", "elon musk", "musk", "biden"}))
TUSCALOOSA_OFFICIALS = frozenset({"walt maddox", "kip tyner"})


def red(text: str, officials: frozenset[str] = frozenset()) -> str:
    return R.redact(text, official_names=officials)


def test_the_chair_calling_a_resident_with_their_address():
    out = red("Thank you. Next, Johnathan Pemberton of 412 Elmwood Street, you have three minutes.")
    assert out == f"Thank you. Next, Johnathan P. of {ADDRESS_MASK}, you have three minutes."


def test_the_sign_up_sheet_form():
    assert red("Mike Dunleavy, 96 Maple Street. Uh, I am here about the noise") == (
        f"Mike D., {ADDRESS_MASK}. Uh, I am here about the noise"
    )


def test_next_speaker_in_lower_case_captions():
    out = red("okay next speaker is johnathan pemberton and then we will hear from staff")
    assert "pemberton" not in out.lower()
    assert "Johnathan P." in out


def test_self_introduction_with_a_middle_name_never_keeps_the_surname():
    out = red("Good evening. My name is Mary Ann Whitcombe and I live at 1204 Oak Ridge Drive in Ward 3.")
    assert "Whitcombe" not in out and "1204" not in out and "Oak Ridge" not in out
    assert "My name is Mary W." in out
    assert f"I live at {ADDRESS_MASK}" in out


def test_im_and_live_self_introduction():
    out = red("I'm Linda Castellano, a resident of District 4, and I oppose the rezoning.")
    assert out.startswith("I'm Linda C., a resident")


def test_a_neighbour_named_mid_speech():
    out = red("My neighbor Bob Hartwell has had water in his basement every spring since the plant opened.")
    assert "Hartwell" not in out
    assert "neighbor Bob H. has had water" in out


def test_thank_you_and_courtesy_titles():
    assert red("Thank you, Mr. Pemberton. Who is next?") == "Thank you, Mr. P. Who is next?"
    assert red("Thank you, Jane Doolittle.") == "Thank you, Jane D."
    assert red("Dr. Robert Okonkwo testified that") == "Dr. Robert O. testified that"


def test_possessive_surname():
    assert red("we agree with Kevin Marchetti's plan") == "we agree with Kevin M.'s plan"


def test_a_roster_official_of_that_government_keeps_their_name():
    text = "Thank you, Mayor. Walt Maddox said the council would vote. Councilman Kip Tyner agreed with Walt Maddox."
    assert red(text, TUSCALOOSA_OFFICIALS) == text
    # The same name elsewhere, with no roster match, is shortened.
    assert "Walt M." in red("Walt Maddox said the council would vote.")


def test_an_office_title_keeps_the_name_as_a_public_role():
    text = "Commissioner Darlene Fairbanks moved to approve, and Council Member Joe Roebuck seconded."
    assert red(text) == text


def test_a_public_figure_on_the_allow_list_is_kept():
    text = "He said Donald Trump and Elon Musk would bring the data center here."
    assert red(text) == text


def test_mark_highlighting_is_kept_around_the_shortened_name():
    out = red("Next speaker is <mark>Kevin</mark> <mark>Marchetti</mark>, who spoke about the <mark>data center</mark>.")
    assert out == "Next speaker is <mark>Kevin M.</mark>, who spoke about the <mark>data center</mark>."
    out = red("my name is John Pemberton and the <mark>fluoride</mark> in our water")
    assert out == "my name is John P. and the <mark>fluoride</mark> in our water"
    assert out.count("<mark>") == out.count("</mark>")


def test_mark_inside_an_address_stays_balanced():
    out = red("I live at 77 <mark>Water</mark> Street and the bills doubled")
    assert out == f"I live at <mark>{ADDRESS_MASK}</mark> and the bills doubled"


def test_ordinary_words_entities_and_places_are_left_alone():
    for text in (
        "my name is on the list and I am happy to be here",
        "I'm going to talk about the <mark>data center</mark>. This is Main Street.",
        "We met at the John Smith Park pavilion and Jones Construction did the work.",
        "Will Council approve the Grant Funding agreement?",
        "the Cheyenne Senior Center is what a lot of people refer to",
        "Thank you, Madam Chair.",
    ):
        assert red(text) == text, text


def test_a_lone_first_name_is_already_first_l():
    assert red("Thank you, Tatiana. Next item.") == "Thank you, Tatiana. Next item."


def test_segments_split_a_name_across_cues():
    cues = ["thank you. next speaker is Johnathan", "Pemberton of 12 Elm Street.", "I live here"]
    out = R.redact_segments(cues)
    assert out[0] == "thank you. next speaker is Johnathan P."
    assert "Pemberton" not in out[1] and ADDRESS_MASK in out[1]
    assert out[2] == "I live here"


def test_empty_and_none_pass_through():
    assert red("") == ""
    assert R.redact(None) is None


@pytest.mark.parametrize(
    "name,expected",
    [("Dana Ruizworth", "Dana R."), ("Jane Q. Doolittle", "Jane D."), ("Bob E.", "Bob E."), ("Audrey", "Audrey"),
     ("Mr. Carl Benton Jr.", "Carl B.")],
)
def test_shorten_full_name(name, expected):
    assert shorten_full_name(name) == expected


def test_shorten_full_name_keeps_an_official():
    assert shorten_full_name("Walt Maddox", official_names=TUSCALOOSA_OFFICIALS) == "Walt Maddox"


def test_keys():
    assert official_name_key("Walter A. Maddox Jr.") == "walter maddox"
    assert place_key("al", "Tuscaloosa Government") == "AL|tuscaloosa"
    assert place_key("AL", "City of Tuscaloosa") == "AL|tuscaloosa"


def test_default_redactor_reads_the_reviewed_public_figure_seed():
    assert redact_person_names("Donald Trump visited.") == "Donald Trump visited."


def test_the_packaged_public_figure_list_matches_the_reviewed_seed():
    """The API ships without dbt_project/, so the allow-list is a generated copy; it must not drift from the seed."""
    from core_lib.privacy._public_figures_data import PUBLIC_FIGURES
    from core_lib.privacy.given_names import SEED
    from core_lib.privacy.names import load_public_figures_csv

    if not SEED.is_file():
        pytest.skip("dbt seed not in this checkout")
    assert PUBLIC_FIGURES == load_public_figures_csv(SEED), "run: python -m core_lib.privacy.given_names --write"


def test_school_board_text_masks_every_private_name():
    """A resident at a school board may be a student: no name at all, not even "First L." or a lone first name."""
    out = R.redact(
        "Thank you, Emma. Next speaker is Jacob Pemberton, a junior at Central. Mr. Okafor agreed. "
        "Superintendent Dana Whitley responded.",
        school=True,
    )
    assert "Emma" not in out and "Jacob" not in out and "Pemberton" not in out and "Okafor" not in out
    assert out.startswith("Thank you, [name]. Next speaker is [name], a junior")
    assert "Superintendent Dana Whitley" in out  # a public role keeps the name


def test_is_school_board():
    from core_lib.privacy import is_school_board

    assert is_school_board("Tuscaloosa City Schools")
    assert is_school_board(None, "school_district")
    assert is_school_board("Tuscaloosa", None, "Board of Education regular meeting")
    assert not is_school_board("Tuscaloosa", "municipality", "City Council")


# #2607: the Biloxi short-term rental passage served with the address in it.
def test_caption_split_house_number_is_masked():
    text = "that wishes to address the council? Mr. Foster. Yeah, I'm here for the short-term rental coming up at 160. 60 Brierfield Avenue. And I..."
    out = redact_person_names(text)
    assert "Brierfield" not in out and "160" not in out
    assert f"coming up at {ADDRESS_MASK}" in out
    assert "Mr. F." in out


def test_house_address_with_no_cue_is_masked():
    out = redact_person_names("The rental is 412 N. Oak Street and it is loud every weekend.")
    assert "Oak Street" not in out and ADDRESS_MASK in out


def test_measurements_and_routes_are_not_addresses():
    for text in ("The site is 300 acres on Ridge Road.", "They want 20 homes along Mill Creek Road.", "Traffic on Route 9 is bad."):
        assert ADDRESS_MASK not in (redact_person_names(text) or "")


# #4420 (owner, 2026-12-17): "we dont want personal adresses. In general business addresses i think are ok".
def test_mask_reads_as_plain_words():
    assert ADDRESS_MASK == "(address removed)"
    out = redact_person_names("I live at 412 Elm Street and the bills doubled.")
    assert out == "I live at (address removed) and the bills doubled."


def test_stored_old_mask_is_shown_in_plain_words():
    assert redact_person_names("Rezoning of [address] was approved.") == "Rezoning of (address removed) was approved."


def test_business_address_is_kept():
    for text in (
        "Special use permit for a convenience store at 1200 Maxham Road was denied.",
        "The liquor license for Main Street Grill, 45 Broad Street, was approved.",
        "Contract with Acme Paving LLC of 300 Industrial Parkway.",
        "The data center would be built at 5100 Commerce Drive.",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK not in out, out


def test_home_address_is_removed_even_near_a_business_word():
    for text in (
        "I live at 18 Pine Lane, right behind the store.",
        "Rezoning of 12 Main Street from residential to commercial.",
        "The fence at 1 Pinehurst Drive is too tall for the historic district.",
        "Mike Smith, 96 Maple Street, spoke about the restaurant.",
        "The short-term rental at 160 Brierfield Avenue next to the shop is loud.",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK in out, out


# Release review v1.0.0-rc.1 (2026-12-18): a meeting notice keeps its public meeting place, and a speaker introduced as
# "Name of/from <address>" never keeps theirs, even when a public place is named in the same sentence.
def test_meeting_place_in_a_notice_is_kept():
    for text in (
        "The regular meeting will be held at City Hall Council Chambers, 2201 University Blvd.",
        "The meeting will be held at 2201 University Blvd.",
        "Public hearing at the Municipal Building, 100 Main Street. Residents are invited to attend.",
        "Meeting location: Annex Building, 714 Greensboro Avenue.",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK not in out, out


def test_speaker_address_is_removed_even_beside_a_public_place():
    for text in (
        "I live at 45 Elm Street",
        "Mike Smith, 96 Maple Street",
        "At City Hall, Mike Smith, 96 Maple Street, spoke.",
        "At City Hall, Mike Smith of 45 Elm Street spoke against it.",
        "At the library board meeting, Jane Doe from 12 Oak Avenue asked for longer hours.",
        "At the public hearing, Mike Smith of 45 Elm Street spoke.",
        "rezoning 12 Main St from residential to commercial",
        "The meeting will be held at my house at 45 Elm Street.",
        # Review of PR #4602: "at", "on" or no word after a speaker's name, and the next sentence's home words.
        "In the council chambers tonight, Jane Doe at 12 Oak Avenue spoke against the rezoning.",
        "Jane Doe at 12 Oak Avenue near the community center spoke.",
        "At the community center meeting, Mike Smith 45 Elm Street spoke against it.",
        "Speaking at the school board, John Smith at 45 Elm Street. My kids go to school here.",
        "The store traffic is bad says John Smith at 45 Elm Street. We live there.",
        # "Annex" alone is a surname, not a meeting place.
        "John Annex, 45 Elm Street",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK in out, out
        assert "Elm Street" not in out and "Maple Street" not in out and "Oak Avenue" not in out, out


def test_address_with_no_context_stays_removed():
    assert ADDRESS_MASK in redact_person_names("The item is 412 N. Oak Street.")


# #4621: the mask ends at the street address. Words and punctuation after it stay in the quote.
def test_address_mask_keeps_the_words_after_the_street():
    assert redact_person_names("Mike Smith of 45 Elm Street said the road floods.") == (
        f"Mike S. of {ADDRESS_MASK} said the road floods."
    )
    assert redact_person_names("Mike Smith of 45 Elm Street. He said the road floods.") == (
        f"Mike S. of {ADDRESS_MASK}. He said the road floods."
    )
    assert redact_person_names("I live at 412 Elm and the bills doubled.") == (
        f"I live at {ADDRESS_MASK} and the bills doubled."
    )
    assert redact_person_names("Mike Smith of 45 Elm Street, said the road floods.") == (
        f"Mike S. of {ADDRESS_MASK}, said the road floods."
    )
    assert redact_person_names("Mike Smith of 1200 Oak Ridge Drive said the road floods.") == (
        f"Mike S. of {ADDRESS_MASK} said the road floods."
    )


# #4616: a speaker whose surname is also a business or place word ("Church", "Plant") still loses their home address,
# while a real church, plant, or business keeps its address.
def test_speaker_with_place_word_surname_loses_address():
    for text in (
        "Mike Church of 45 Elm Street spoke.",
        "Robert Plant, 45 Elm Street, spoke.",
        "Mike Plant at 45 Elm Street spoke.",
        "Mike Church at 45 Elm Street spoke.",
        "Mike Church from 45 Elm Street spoke.",
        "Mike Church on 45 Elm Street spoke.",
        "Mike Church 45 Elm Street spoke.",
        "At City Hall, Mike Church of 45 Elm Street spoke.",
        "Mike Church, 45 Elm Street, spoke about the plant.",
        "Robert Plant, 45 Elm Street, spoke about the church.",
        "Mike A. Church, 45 Elm Street, spoke.",
        "Robert A. Plant of 45 Elm Street spoke.",
        "Mr. Church of 45 Elm Street spoke.",
        "Mrs. Plant, 45 Elm Street, spoke.",
        "Sarah Bank, 22 Pine Road, spoke.",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK in out, out
        assert "Elm Street" not in out and "Pine Road" not in out, out


def test_real_place_with_church_plant_or_business_word_keeps_address():
    for text in (
        "Main Street Grill, 45 Broad Street",
        "the First Baptist Church at 45 Elm Street",
        "First Baptist Church, 100 Main Street, was approved.",
        "The First Baptist Church, 100 Main Street, was approved.",
        "Acme Paving LLC of 300 Industrial Parkway.",
        "St. Mary Church, 100 Main Street, was approved.",
        "St. Paul Church at 45 Elm Street",
        "St. Mary's Church, 100 Main Street",
        "Mt. Zion Church, 100 Main Street",
        "Grace Church, 100 Main Street",
        "Power Plant, 500 Industrial Blvd.",
        "the Power Plant at 500 Industrial Blvd.",
        "Water Plant, 50 River Road, needs repair.",
        "Joe's Grill, 45 Broad Street",
        "City Bank, 100 Main Street",
        "Chase Bank, 100 Main Street",
    ):
        out = redact_person_names(text)
        assert ADDRESS_MASK not in out, out



def test_a_speakers_address_with_no_street_word_is_removed():
    # #5345: made-up person and street.
    assert red("Pat Example, 12 Brookfield. I want to talk about jobs") == (
        f"Pat E., {ADDRESS_MASK}. I want to talk about jobs"
    )
    assert ADDRESS_MASK in red("Thank you. Pat E., 4 Fox Hollow, and I rent there.")


@pytest.mark.parametrize(
    "text",
    [
        "The plan was adopted in Tuscaloosa County, 2026 Budget.",
        "See Public Hearing, 3 items were on the list.",
        "Since Monday Morning, 40 people have written to us.",
    ],
)
def test_years_and_counts_after_a_comma_are_not_addresses(text):
    assert ADDRESS_MASK not in red(text)


# #5543: headlines open with the address, so nothing comes before it. Every street here is made up.
def test_numbered_street_with_no_word_before_it_is_masked():
    for text, out in (
        ("4127 88th Street demolition ordered; owner later seeks extension", "(address removed) demolition ordered; owner later seeks extension"),
        ("4127 West 88th Avenue rezoning denied", "(address removed) rezoning denied"),
        ("Demolition Ordered for 4127 88th Street Property", "Demolition Ordered for (address removed) Property"),
    ):
        assert redact_person_names(text) == out


def test_home_address_without_its_street_word_is_masked():
    for text, out in (
        ("Short-term rental at 41 Example Hollow fails after neighborhood opposition", "Short-term rental at (address removed) fails after neighborhood opposition"),
        ("Short-term rental at 41 The Hollows fails", "Short-term rental at (address removed) fails"),
        ("41 Examplewood demolition: staff recommends an extension", "(address removed) demolition: staff recommends an extension"),
        ("Septic variances approved for 41 Examplewood, citing groundwater.", "Septic variances approved for (address removed), citing groundwater."),
        ("Carport Variance at 41 Examplewood Approved", "Carport Variance at (address removed) Approved"),
    ):
        assert redact_person_names(text) == out


def test_counts_times_and_routes_near_a_home_word_are_kept():
    for text in (
        "Demolition tabled for 60 Days",
        "Contract Awarded for Demolition of 14 Blighted Houses",
        "18 Properties Declared Public Nuisances, Demolition Authorized",
        "The short-term rental hearing starts at 6 Thursday.",
        "Fence and garage work starts at 10 Central time.",
        "Nuisance lien authorized for Highway 69 North Property",
        "Rezoning approved for 12 Luxury Townhomes with a garage",
        # An agenda's own numbering opens a line too.
        "39 Appeal of the board's decision on a fence permit",
        "Total: 2 Group: Fence Permit 88",
        # No word about a home: a name after a number could be anything.
        "Plan approved for 41 Examplewood",
        "The data center was approved in 2025 Demolition is next.",
    ):
        assert redact_person_names(text) == text


def test_an_address_taken_from_one_text_comes_out_of_another():
    gone = default_redactor().removed_addresses("The permit for 4127 Elmwood Road was put off by two weeks.")
    assert gone == ["4127 Elmwood Road"]
    # The headline says it shorter, in other capitals, or highlighted.
    assert mask_addresses("Patio permit at 4127 Elmwood deferred", gone) == "Patio permit at (address removed) deferred"
    assert mask_addresses("4127 ELMWOOD ROAD permit deferred", gone) == "(address removed) permit deferred"
    assert "4127" not in (mask_addresses("Permit at <mark>4127 Elmwood</mark> Road deferred", gone) or "")
    # Another number, another street and a longer number are other things.
    for text in ("4127 people spoke", "14127 Elmwood Road repaved", "412 Elmwood Road repaved", "Elmwood Road repaved"):
        assert mask_addresses(text, gone) == text
    # A business's address stays (#4420).
    assert mask_addresses("4127 Elmwood Road tattoo shop approved", gone) == "4127 Elmwood Road tattoo shop approved"
    assert mask_addresses(None, gone) is None
    assert default_redactor().removed_addresses(None) == []


def test_long_captions_with_no_full_stop_stay_quick():
    text = "at 12 Examplewood Hollow " * 4000
    began = time.perf_counter()
    assert default_redactor().removed_addresses(text) == []
    assert time.perf_counter() - began < 5
    # The word about a home counts only when it is near the address.
    assert ADDRESS_MASK in (redact_person_names("a carport at 41 Examplewood and " + "more words " * 60) or "")
    assert ADDRESS_MASK not in (redact_person_names("a carport was next " + "more words " * 60 + "at 41 Examplewood") or "")




# --- #5548: every name here is made up ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,served",
    [
        # Four words: three given names and a surname.
        ("License Denied for Maria Elena Rosa Quillfeather", "License Denied for Maria Q."),
        ("The board denied a license for Maria Elena Rosa Quillfeather due to past charges.", "The board denied a license for Maria Q. due to past charges."),
        # A name, then what happened.
        ("John Quillfeather Settlement Authorized", "John Q. Settlement Authorized"),
        ("Settlement Approved in Mary Quillfeather Wrongful Death Lawsuit", "Settlement Approved in Mary Q. Wrongful Death Lawsuit"),
        ("Approve John Quillfeather Settlement", "Approve John Q. Settlement"),
        ("Boundary Agreement with Mary Quillfeather Approved", "Boundary Agreement with Mary Q. Approved"),
    ],
)
def test_a_private_name_in_a_headline_is_shortened_whatever_follows_it(text: str, served: str) -> None:
    assert default_redactor().redact(text) == served


@pytest.mark.parametrize(
    "text",
    [
        # A place, a program or a firm keeps its name, with a result after it or not.
        "John Quillfeather Park Approved",
        "John Quillfeather Memorial Center Settlement Approved",
        "Updated Ward Mary Quillfeather Adopted",
        "Plat for the Mary Ellen Rose Quillfeather Preserve approved",
        "Work on the Mary Ellen Rose Quillfeather and boat launch continues",
        "Main Street Mary Quillfeather Deferred for Further Study",
        "Mary Quillfeather Settlement House Approved",
    ],
)
def test_a_longer_name_of_a_thing_is_not_taken_for_a_person(text: str) -> None:
    assert default_redactor().redact(text) == text


def test_an_official_with_four_names_keeps_them() -> None:
    who = "Maria Elena Rosa Quillfeather"
    assert default_redactor().redact(f"{who} Appointed Chair", official_names=["maria quillfeather"]) == f"{who} Appointed Chair"
    assert default_redactor().redact(f"Mayor {who} Approved the plan") == f"Mayor {who} Approved the plan"


@pytest.mark.parametrize(
    "text,served",
    [
        # Said in capitals before the name: a verb, or what the person is.
        ("Applicant Maria Elena Rosa Quillfeather was denied a license.", "Applicant Maria Q. was denied a license."),
        ("Resolution Commending Maria Elena Rosa Quillfeather on her retirement", "Resolution Commending Maria Q. on her retirement"),
        ("Resolution Honoring John Quillfeather Adopted", "Resolution Honoring John Q. Adopted"),
        ("Council Considers John Quillfeather Lawsuit Settlement", "Council Considers John Q. Lawsuit Settlement"),
        ("The board denied a license for Maria Elena Rosa Quillfeather Jr. this week.", "The board denied a license for Maria Q. Jr. this week."),
        # What the matter is, between the name and the result.
        ("John Quillfeather Operator License Denied", "John Q. Operator License Denied"),
        ("John Quillfeather Height Variance Approved", "John Q. Height Variance Approved"),
        ("John Quillfeather Contract Approved", "John Q. Contract Approved"),
        # A middle initial.
        ("The board denied a variance for John A. Quillfeather at the corner", "The board denied a variance for John Q. at the corner"),
        ("An easement from John A Quillfeather and Mary B Quillfeather", "An easement from John Q. and Mary Q."),
        ("my name is john b quillfeather and i live here", "my name is John Q. and i live here"),
    ],
)
def test_a_private_name_is_shortened_with_what_is_around_it(text: str, served: str) -> None:
    assert default_redactor().redact(text) == served


@pytest.mark.parametrize(
    "text",
    [
        # The word after the three is no surname: a firm, an area, a medal, an agreement.
        "Council hires Jane Mary Quillfeather PLLC for legal services",
        "Zoning Map Amendments for Glen Quillfeather Focus Area",
        "Sandy Beach Boat Launch amenities",
        "Jane Mary Quillfeather Medal of Honor Highway",
        "Contract with Thomas P. Quillfeather and Associates, LLC",
        # The second word is a thing, so nobody is named.
        "Austin Lease Agreement Approved",
        "Savannah Stormwater Contract Authorized",
        "Hamilton Appeal Continued",
        "Del Valle Drive-Thru Appeal",
        "San Francisco Budget and Finance Committee Meeting",
        # A letter that isn't a middle initial, and things named for a person.
        "Interviews for Ward I Vacancy",
        "City of San Antonio B Session",
        "Agreement with Sherry L. Quillfeather Trust",
        "Work on James I. Quillfeather Jr. Parkway East",
        "my name is john a resident of ward two",
    ],
)
def test_what_only_looks_like_a_name_is_left_alone(text: str) -> None:
    assert default_redactor().redact(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "Mary Ellen Quillfeather Appointment Approved",
        "Mary Ellen Quillfeather Resignation",
        "Mary Ellen Quillfeather Appointment Hearing Set",
        "Resolution Honoring Mary E. Quillfeather Adopted",
        "Mary E. Quillfeather was thanked for her work",
    ],
)
def test_an_official_keeps_a_middle_name_or_initial(text: str) -> None:
    assert default_redactor().redact(text, official_names=["mary quillfeather"]) == text


def test_a_title_with_only_a_suffix_after_it_is_no_name() -> None:
    assert default_redactor().redact("the council. Mr. Jr. moves to speak") == "the council. Mr. Jr. moves to speak"
