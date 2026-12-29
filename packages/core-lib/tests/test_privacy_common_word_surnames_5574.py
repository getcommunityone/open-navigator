"""Surnames that are common words, or that end a place's name (#5574): "Susan Hall", "Mary Lane". Every person is made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.names import _SURNAMES_MOSTLY_PEOPLE, _SURNAMES_MOSTLY_PLACES, _WORD_SURNAMES, default_redactor

REDACT = default_redactor().redact


def _cases(text: str) -> list[str]:
    return [case.strip() for case in text.strip().splitlines()]


# ---------------------------------------------------------------------------------------------------- a sign of a person
@pytest.mark.parametrize("last", sorted(_WORD_SURNAMES))
def test_a_clear_sign_of_a_person_shortens_every_such_surname(last: str) -> None:
    word, short = last.title(), last[0].upper()
    for before, after in (
        ("My name is ", " and I live here."), ("I'm ", " and I live here."), ("Mrs. ", " objected."), ("Resident ", " objected."),
        ("Applicant ", ", for a fence"), ("Applicant: ", ""), ("The applicant, ", ", requested approval."),
        ("", " asked about parking."), ("", " told the council the road floods."), ("", " requested a variance."),
        ("", ", a resident, opposed it."), ("- **", "** (resident): opposed the item"),
        ("- **", "** (resident of Ward 2): opposed"), ("- **", ":** Stated she is opposed."), ('"The road floods," said ', "."),
        ("", " Jr. spoke against the item."), ("Moved by ", ", seconded by all."),
    ):
        assert REDACT(f"{before}Susan {word}{after}") == f"{before}Susan {short}.{after}".replace("..", "."), before + after
        # A middle initial or a middle name changes nothing.
        assert REDACT(f"{before}Susan J. {word}{after}") == f"{before}Susan {short}.{after}".replace("..", ".")
        assert REDACT(f"{before}Susan Ann {word}{after}") == f"{before}Susan {short}.{after}".replace("..", ".")
    assert REDACT(f"Susan {word}, 12 Oak Street, opposed it.") == f"Susan {short}., (address removed), opposed it."
    assert REDACT(f"Thank you Mr. {word} I appreciate it.") == f"Thank you Mr. {short}. I appreciate it."
    assert REDACT(f"MR. {last.upper()} ASKED ABOUT PARKING.") == f"MR. {short}. ASKED ABOUT PARKING."
    assert REDACT(f"- **Zork {word}** (resident): opposed") == f"- **Zork {short}.** (resident): opposed"
    assert REDACT(f"my name is mary {last} and i live here") == f"my name is Mary {short}. and i live here"
    assert REDACT(f"thank you mr {last} for coming") == f"thank you mr {short}. for coming"


@pytest.mark.parametrize("last", sorted(_SURNAMES_MOSTLY_PEOPLE))
def test_a_surname_that_is_mostly_a_persons_is_shortened_with_no_sign(last: str) -> None:
    name, short = f"Susan {last.title()}", f"Susan {last[0].upper()}."
    for before, after in (
        ("Comments from Ann Q., ", " and others."), ("The board thanked ", " for her work."), ("Motion by ", ", seconded by all."),
        ("The council gave a plaque to ", "."), ("", " requested approval."),
    ):
        assert REDACT(before + name + after) == f"{before}{short}{after}".replace("..", ".")


@pytest.mark.parametrize("last", sorted(_SURNAMES_MOSTLY_PLACES))
def test_a_surname_that_is_mostly_a_places_stays_with_no_sign(last: str) -> None:
    name = f"Susan {last.title()}"
    for text in (f"Repairs on {name} approved", f"{name} closure tabled", f"Residents of {name} spoke in opposition.", f"{name} approved"):
        assert REDACT(text) == text


@pytest.mark.parametrize(
    ("text", "want"),
    [
        # The first name is a word or a month
        ("My name is Bill Hall and I live here.", "My name is Bill H. and I live here."),
        ("my name is bill hall and i live here", "my name is Bill H. and i live here"),
        ("Mrs. June Hall objected.", "Mrs. June H. objected."),
        ("My name is April Long.", "My name is April L."),
        ("- **Bill Hall** (resident): opposed the project", "- **Bill H.** (resident): opposed the project"),
        ("Resident Mark Hall opposed the rezoning.", "Resident Mark H. opposed the rezoning."),
        ("Applicant Mark Hall, for a fence", "Applicant Mark H., for a fence"),
        ("- **Mark Hall**: opposed the project", "- **Mark H.**: opposed the project"),
        ("Penny Long, a resident, opposed it.", "Penny L., a resident, opposed it."),
        ("Bob E., and Grace Hall (mother of a commissioner).", "Bob E., and Grace H. (mother of a commissioner)."),
        ("**April Hall Quenby** (address on file)", "**April Q.** (address on file)"),
        ("Mark Wood asked about parking.", "Mark W. asked about parking."),
        # After a title, and with no full stop between two speakers
        ("Ms. Hall Yes, thank you.", "Ms. H. Yes, thank you."),
        ("Next is Mr. Hall Ms. Doe is after.", "Next is Mr. H. Ms. D. is after."),
        ("Ms. Church said no.", "Ms. C. said no."),
        ("A resident, Susan Lane, opposed it.", "A resident, Susan L., opposed it."),
        ("Susan Lane, who lives nearby, objected.", "Susan L., who lives nearby, objected."),
        ("Susan Lane also spoke.", "Susan L. also spoke."),
        ("In memory of Susan Lane", "In memory of Susan L."),
        ("Comments came from Susan J. Lane.", "Comments came from Susan L."),
        # A greeting, when the first name is a person's
        ("This is Susan Lane, I live here.", "This is Susan L., I live here."),
        ("Thank you, Susan Lane. Next speaker.", "Thank you, Susan L. Next speaker."),
        # A family name before it
        ("My name is Susan Quenby Hall.", "My name is Susan H."),
        ("My name is Susan Ann Quenby Hall.", "My name is Susan H."),
        ("My name is Susan South Hall", "My name is Susan H."),
        ("Mrs. Susan Quenby Hall objected.", "Mrs. Susan H. objected."),
        ("- **Susan Quenby Hall**: opposed", "- **Susan H.**: opposed"),
        ("Susan Hall Quenby asked.", "Susan Q. asked."),
        ("Ann Good Quenby asked.", "Ann Q. asked."),
        ("My name is Susan Ann Day and I live here.", "My name is Susan D. and I live here."),
        ("Mrs. Susan Ann Day objected.", "Mrs. Susan D. objected."),
        ("Coach Susan Day retired.", "Coach Susan D. retired."),
        ("Demographer Susan Parks presented a map.", "Demographer Susan P. presented a map."),
        ("Appointed Susan Law to the board", "Appointed Susan L. to the board"),
        ("**Penny Law** defended the manager", "**Penny L.** defended the manager"),
        ("Austin Lane asked about parking.", "Austin L. asked about parking."),
        ("The applicant (Susan Lane) said the lot floods.", "The applicant (Susan L.) said the lot floods."),
        # Never half a name: "Susan Q. Long"
        ("Comments came from Susan Quenby Long.", "Comments came from Susan L."),
        ("Pat Quenby Little League", "Pat Q. Little League"),
        # The surname isn't the last word, or is an ordinary word itself
        ("Susan Hall Wood (resident) opposed it.", "Susan W. (resident) opposed it."),
        ("Susan Banks White asked.", "Susan W. asked."),
        ("Susan Lane Quenby spoke.", "Susan Q. spoke."),
        ("Hi, my name is Susan, Susan Lane.", "Hi, my name is Susan, Susan L."),
        ("Susan Little Wolf was reappointed.", "Susan W. was reappointed."),
        # Headlines and capitals
        ("Susan Hall Variance Approved", "Susan H. Variance Approved"),
        ("Susan Hall Rezoning", "Susan H. Rezoning"),
        ("SUSAN HALL AND TOM DOE OPPOSED IT.", "SUSAN H. AND TOM D. OPPOSED IT."),
        ("the Susan Hall case", "the Susan H. case"),
        ("Tom Mills, Bob Fields and Ann Banks asked.", "Tom M., Bob F. and Ann B. asked."),
        # Possessives
        ("Susan Hall's letter was read.", "Susan H.'s letter was read."),
        ("Susan Waters' office replied.", "Susan W.'s office replied."),
        ("Mr. Banks' house", "Mr. B.'s house"),
        # A zoning board's case number
        ("ZBA 12-26 Susan Hall variance", "ZBA 12-26 Susan H. variance"),
        ("ZBA 12-26, Susan Church: fence variance", "ZBA 12-26, Susan C.: fence variance"),
        ("ZBA 12-26, Susan J. Church: fence variance", "ZBA 12-26, Susan C.: fence variance"),
        ("ZBA 12-26 Susan Day variance", "ZBA 12-26 Susan D. variance"),
        ("Case 12-26 Susan Quenby variance", "Case 12-26 Susan Q. variance"),
        # Captions
        ("my name is susan long i live here", "my name is Susan L. i live here"),
        ("my name is susan ann lane and i live here", "my name is Susan L. and i live here"),
        ("thank you miss hall for coming", "thank you miss H. for coming"),
        ("miss lane are you with us", "miss L. are you with us"),
        ("congratulations to miss long and her team", "congratulations to miss L. and her team"),
        # Two initials for a first name
        ("AJ Hall spoke against the item.", "AJ H. spoke against the item."),
        ("My name is TJ Lane.", "My name is TJ L."),
        ("TJ Banks, a resident, asked about parking.", "TJ B., a resident, asked about parking."),
    ],
)
def test_a_person_is_shortened_in_every_shape(text: str, want: str) -> None:
    assert REDACT(text) == want


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("- **Zork Quenby** (resident): opposed", "- **Zork Q.** (resident): opposed"),
        ("- **Zork Quenby (resident)**: opposed", "- **Zork Q. (resident)**: opposed"),
        ("- **Zork Quenby** (Resident): opposed", "- **Zork Q.** (Resident): opposed"),
        ("- **Zork Quenby** (resident of Ward 2): opposed", "- **Zork Q.** (resident of Ward 2): opposed"),
        ("- **Zork Quenby** (homeowner of 37 years): opposed", "- **Zork Q.** (homeowner of 37 years): opposed"),
        ("- **Zork Q. Quenby** (resident): opposed", "- **Zork Q.** (resident): opposed"),
        ("- **Zork Ann Quenby** (Ward 2 resident): opposed", "- **Zork Q.** (Ward 2 resident): opposed"),
        ("- **Zork Quenby**, a District 2 resident, opposed", "- **Zork Q.**, a District 2 resident, opposed"),
        ("- **Will Quenby** (resident): opposed the item", "- **Will Q.** (resident): opposed the item"),
        ("- **Tuesday Quenby** (resident): opposed the item", "- **Tuesday Q.** (resident): opposed the item"),
        ("- **Deacon Zork Quenby** (resident): opposed", "- **Deacon Zork Q.** (resident): opposed"),
        ("- **Zork Pastor** (resident): opposed", "- **Zork P.** (resident): opposed"),
    ],
)
def test_a_resident_listed_in_bold_is_shortened_whatever_the_first_name(text: str, want: str) -> None:
    assert REDACT(text) == want


def test_a_name_split_over_two_captions() -> None:
    for cues, want in (
        (["Thank you Mr. Hall", "I appreciate it."], ["Thank you Mr. H.", "I appreciate it."]),
        (["THANK YOU, MR. HALL", "NEXT SPEAKER"], ["THANK YOU, MR. H.", "NEXT SPEAKER"]),
        (["next speaker is mary", "lane i live on the north side"], ["next speaker is Mary L.", "i live on the north side"]),
    ):
        assert default_redactor().redact_segments(cues) == want


# ----------------------------------------------------------------------------------------------------- a sign of a place
# Not "Short": it ends no place's name in the list the filter reads, so it is any other surname there.
@pytest.mark.parametrize("last", sorted(_WORD_SURNAMES - {"short"}))
def test_a_clear_sign_of_a_place_keeps_every_such_name(last: str) -> None:
    name = f"Curtis {last.title()}"
    for text in (
        f"The Town of {name} asked the county for water.", f"Residents on {name} said the noise is constant.",
        f"The event at {name} is free.", f"{name} renovation approved", f"Repairs near {name}", f"{name} Basketball",
    ):
        assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        The Supreme Court said the ordinance is valid.
        U.S. Supreme Court said
        Mount Pleasant Missionary Baptist Church testified in support.
        First Baptist Church said it will host the shelter.
        First Baptist Church Carrollton said it will host the shelter.
        Pilgrim Baptist Church (next-door neighbor) objected
        Benton Lake Elem asked for a crossing guard.
        **Pilgrim Baptist Church** (neighbor): objected
        Grace Church said it will host the shelter.
        Grace Church requested a permit
        Applicant Grace Church, for a sign
        Chase Bank said it will close the branch.
        The Town of Hope Mills asked the county for water service.
        Residents of Maggie Lane spoke in opposition.
        Residents on Taylor Lane said the noise is constant.
        Residents on South Taylor Street expressed concern.
        A letter from the Presiding Judge, Austin Municipal Court, was read.
        Taylor Community Church said it will host the shelter.
        The committee heard from a resident (Resident, Taylor Lane)
        A consulting contract with Willis Towers Watson
        RUDG LLC for Claude Pepper Towers
        Sierra Towers board president
        Solomon Towers redevelopment
        Funding for Lincoln Towers approved
        Tracey Towers
        St. John Towers redevelopment
        This is Franklin Street
        Thank you, Lincoln Park
        The park's name is Lincoln Park
        Item 2 (Jim Marshall Way)
        Honorary Reverend Dr. Susan Quenby Way
        The street is named Coach Susan Quenby Way.
        The road will be named Malcolm X Way.
        land fronting Clinton Street at the corner
        rezoning for 3.5 acres at 2246 Susan J Street from Planned Industrial to Light Industrial
        The property is adjacent to Tom Lee Park and the river.
        Hunter B. Anderson Park needs new trash cans.
        The former Calvin B. Taylor Bank is a museum.
        Miss Diamond Bar Court visited the council.
        CDBG-DR Local Street Reconstruction
        **Mount Ida Road and Marie Street** (Public Works): Requested a signal.
        **Quenby Avenue and Brianna Lane** - Requested due to the distance
        """
    ),
)
def test_courts_churches_towers_and_streets_stay(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        India Day in Wisconsin
        India Day Parade
        Republic of India Day
        as University of Houston Day at the Capitol
        Texas recognizes March 4 as Dallas Day.
        Darwin Day proclamation
        Malcolm X Day
        Mother Teresa Day
        Franklin Day trails booth
        Lincoln Day
        known as ADA Day
        HOLIDAY-JOHN LEWIS DAY
        The contract added a Kelly Day for firefighters
        recognizing March 30 as Doctor Day in the state
        WORLD MS DAY
        January 31 as MS Action Day
        I Am Enough Empowerment Day
        Rose Day 2022
        Greater Augusta Day and Leadership Augusta Day
        National Mario Day
        Robert E. Lee Day
        January 10, 2026, as Dr. Quenby Day
        Herb Day May 2; vendor applications open.
        Family Day Homes
        Proclaiming Susan Quenby Day
        Recognizing Dr. Susan Quenby Day
        **Shauna Quenby Day (Item 31)**
        Construction for 2026 Barrett Law sidewalk replacement
        The benefit does not violate Taylor Law or collective bargaining.
        Brady Law regulations; voluntary do not sell list
        Jenna Quinn Law
        Grant Allen Law
        Peeping Tom Law
        The clinic is a partnership with UC Davis Law and others.
        prohibit use in contracts and MS law.
        Lee Law Firm
        Family Law update
        Housing Laws
        State Laws
        """
    ),
)
def test_days_and_laws_stay(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        The Town of John Day, Oregon
        Baltimore County: Perry Hall, White Marsh and Towson
        Perry Hall Manor sewer line
        Clark Mills water district
        Wilson Mills, NC water grant
        Charlotte Hall library
        Clay Banks boat ramp
        Lake Mills downtown plan
        Taft Mills Group update
        the fate of Frank Murphy Hall of Justice.
        South Dakota Hall of Fame
        The Babe Ruth Hall of Fame
        renovation of Thalia Mara Hall complex
        Renovations include Curtis Hall pool
        The event at Curtis Hall is free
        Renovation of Perry Hall approved
        Lincoln Hall roof
        at Perry Hall and Lincoln Hall
        the Mark Hall gym
        Upcoming exhibits at Colton Hall
        Colton Hall Museum opens
        Colton Hall Art Exhibits
        Colton Hall has returned
        The Bud Long Pool reopens
        Martin Hall Basketball
        Dorothy Day House
        Phil Long Dealerships
        William Waters Plaza gazebo
        a nursing home, Kimberly Hall South, was approved
        The office moved to Clark Hall.
        renovation of Little John Park at the river
        Sean Q. of Cleveland Metro Parks said the bridge is closed.
        Discover Marietta Parks
        JD Powers awards
        Residents of Crystal Beach spoke.
        Allen Park asked the county for funding.
        Austin Parks staff presented the plan.
        Madison Parks budget approved
        Houston Parks and Recreation Department
        Houston Parks & Rec budget approved
        Kirkland Parks and Community Foundation donation
        St. Paul Parks and Recreation
        Friends of Warner Parks grant
        Hamilton Parks Conservancy grant approved
        New lights at Smith and Jefferson Parks
        Merced and San Joaquin Rivers
        the Edward Waters University track
        FERC license for Jackson Mills and Mine Falls hydro projects
        irrigation for Laurel Fields
        Laurel Fields Irrigation
        The MS River is rising.
        Riverside Dr. Bridge replacement
        Lakeshore Dr. Park improvements
        Accept grant for Lincoln Park playground
        Franklin Street closure approved
        Case 24-10 Highland Park rezoning
        Family Court scanner
        Power Plant upgrade
        Mark Street
        **Franklin Street** (Phase 2)
        **Quenby Farms** (resident program)
        **Anonymous Caller** (resident)
        **Concerned Citizen** (resident)
        **Councilmember Quenby** (resident)
        """
    ),
)
def test_towns_halls_and_parks_stay(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        Rosa Parks
        Rosa L. Parks scholarship
        Rosa Parks Place apartments
        Gordon Parks Elem.
        a school named for Sandra Day O'Connor
        Park designed by Frederick Law Olmsted
        Jesse C. Long Interchange
        Cleveland Little Dribblers
        """
    ),
)
def test_people_known_to_everyone_and_what_is_named_for_them_stay(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        my name is susan good evening
        my name is susan way over there
        waiting on mr good evening everyone
        doctor good evening supervisor
        thank you mr. parks and recreation is next
        we miss long lines
        you really miss good food
        we do miss way too many spots
        They locate defendants who miss court.
        It is costly to miss court.
        """
    ),
)
def test_captions_that_carry_on_stay(text: str) -> None:
    assert REDACT(text) == text


def test_the_same_town_is_a_person_when_the_text_says_so() -> None:
    assert REDACT("Mr. Perry Hall objected.") == "Mr. Perry H. objected."
    assert REDACT("Perry Hall objected to the plan.") == "Perry H. objected to the plan."
    assert REDACT("- **Allen Park** (resident): opposed") == "- **Allen P.** (resident): opposed"


def test_an_official_with_such_a_surname_is_kept() -> None:
    for text in ("Susan Hall presented a plan.", "Motion by Susan Hall to approve.", "Mr. Hall moved to approve.", "Susan Lane asked."):
        assert default_redactor().redact(text, official_names={"susan hall", "susan lane"}) == text
    assert REDACT("Mayor Susan Hall spoke.") == "Mayor Susan Hall spoke."


# ------------------------------------------------------------------------------------------------- a school board's text
@pytest.mark.parametrize("last", sorted(_WORD_SURNAMES))
def test_a_school_board_masks_such_a_name(last: str) -> None:
    word = last.title()
    for first in ("Emily", "Emily J.", "Emily Ann", "Mark", "Hunter", "Grace", "Madison"):
        if (first, last) == ("Grace", "church"):
            continue
        assert REDACT(f"{first} {word} won the spelling bee.", school=True) == "[name] won the spelling bee."
    assert REDACT(f"Hi, I'm Emily {word} and I'm a junior.", school=True) == "Hi, I'm [name] and I'm a junior."
    assert REDACT(f"Thank you, Emily {word}.", school=True) == "Thank you, [name]."
    assert REDACT(f"This is Emily {word}.", school=True) == "This is [name]."
    assert REDACT(f"my name is emily {last} and i go to the high school", school=True) == "my name is [name] and i go to the high school"


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Mark Hall, a junior, sang.", "[name], a junior, sang."),
        ("Drew Weeks won the spelling bee.", "[name] won the spelling bee."),
        ("Student Hunter Banks won the spelling bee.", "Student [name] won the spelling bee."),
        ("Emily Quenby Hall won the spelling bee.", "[name] won the spelling bee."),
        ("My name is June Hall and I'm in fifth grade.", "My name is [name] and I'm in fifth grade."),
        ("AJ Hall won the spelling bee.", "[name] won the spelling bee."),
        ("An award for Emily Park", "An award for [name]"),
    ],
)
def test_a_student_is_masked_in_every_shape(text: str, want: str) -> None:
    assert REDACT(text, school=True) == want


@pytest.mark.parametrize(
    "text",
    _cases(
        """
        Repairs at Emily Park approved
        Between Oak Street and Curtis Street.
        The bus stops at Allen Street and Dale Lane.
        The bus stops at Dale Lane and Allen Street.
        New playground for Kennedy Park.
        Franklin Street campus will close.
        Donation from Bethany Church accepted
        Lincoln Hall renovation bid
        Proclaiming Susan Quenby Day
        Floyd Lamb Park is booked.
        Kohaniki Beach Park
        May Day (May 1) concert
        An Elder Law clinic
        """
    ),
)
def test_places_in_a_school_boards_text_stay(text: str) -> None:
    assert REDACT(text, school=True) == text
