"""A hidden address is said in words that name its Census area (#5560, #5636). Every address and name here is made up."""

from __future__ import annotations

import asyncio

import pytest
from core_lib.privacy.home_area import (
    HOMES_SQL,
    Home,
    address_in_words,
    load_homes,
    without_names,
)
from core_lib.privacy.names import ADDRESS_MASK, default_redactor

M = ADDRESS_MASK
AREA = "the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave"
IN_AREA = Home(AREA, called_home=True)
HOME = Home(called_home=True)

# text, with an area, a home without one, and an address our records don't call a home
SENTENCES = [
    (
        f"Variance approved for {M}.",
        f"Variance approved for a home in {AREA}.",
        "Variance approved for a home (address not shown).",
        "Variance approved for an address (not shown).",
    ),
    (
        f"Rezoning of {M} from R-1 to R-2",
        f"Rezoning of a home in {AREA} from R-1 to R-2",
        "Rezoning of a home (address not shown) from R-1 to R-2",
        "Rezoning of an address (not shown) from R-1 to R-2",
    ),
    (
        f"The council voted to rezone {M} to R-2.",
        f"The council voted to rezone a home in {AREA} to R-2.",
        "The council voted to rezone a home (address not shown) to R-2.",
        "The council voted to rezone an address (not shown) to R-2.",
    ),
    # a sentence can open with it
    (
        f"{M} was declared a public nuisance.",
        f"A home in {AREA} was declared a public nuisance.",
        "A home (address not shown) was declared a public nuisance.",
        "An address (not shown) was declared a public nuisance.",
    ),
    (
        f"The board met. {M} was discussed.",
        f"The board met. A home in {AREA} was discussed.",
        "The board met. A home (address not shown) was discussed.",
        "The board met. An address (not shown) was discussed.",
    ),
    # a place that stands by itself is "in" the area, never "at a home"
    (
        f"The property at {M} was rezoned.",
        f"The property in {AREA} was rezoned.",
        "The property (address not shown) was rezoned.",
        "The property (address not shown) was rezoned.",
    ),
    (
        f"Demolish the house located at {M}, with a lien.",
        f"Demolish the house located in {AREA}, with a lien.",
        "Demolish the house (address not shown), with a lien.",
        "Demolish the house (address not shown), with a lien.",
    ),
    (
        f"A cell tower at {M}",
        f"A cell tower in {AREA}",
        "A cell tower (address not shown)",
        "A cell tower (address not shown)",
    ),
    (
        f"A garden, located at {M}, was funded.",
        f"A garden, located in {AREA}, was funded.",
        "A garden (address not shown), was funded.",
        "A garden (address not shown), was funded.",
    ),
    (
        f"The easement located at {M} was released.",
        f"The easement located in {AREA} was released.",
        "The easement located at an address (not shown) was released.",
        "The easement located at an address (not shown) was released.",
    ),
    # the mask in front of its noun
    (
        f"Funds for the {M} litigation, with a cap",
        f"Funds for the litigation about a home in {AREA}, with a cap",
        "Funds for the litigation about a home (address not shown), with a cap",
        "Funds for the litigation about an address (not shown), with a cap",
    ),
    (
        f"Vote on the {M} development project was tabled",
        f"Vote on the development project in {AREA} was tabled",
        "Vote on the development project (address not shown) was tabled",
        "Vote on the development project (address not shown) was tabled",
    ),
    (
        f"{M} rezoning request denied",
        f"Rezoning request at a home in {AREA} denied",
        "Rezoning request at a home (address not shown) denied",
        "Rezoning request at an address (not shown) denied",
    ),
    (
        f"Approved an {M} fence permit.",
        f"Approved a fence permit at a home in {AREA}.",
        "Approved a fence permit at a home (address not shown).",
        "Approved a fence permit at an address (not shown).",
    ),
    (
        f"Demolition Ordered at {M} Appeal Denied",
        f"Demolition Ordered at a home in {AREA} Appeal Denied",
        "Demolition Ordered at a home (address not shown) Appeal Denied",
        "Demolition Ordered at an address (not shown) Appeal Denied",
    ),
    # what is left of the address around it goes too
    (
        f"Fence at 12 1/{M} approved",
        f"Fence at a home in {AREA} approved",
        "Fence at a home (address not shown) approved",
        "Fence at an address (not shown) approved",
    ),
    (
        f"Permit for {M} SW, Unit 4B, was denied",
        f"Permit for a home in {AREA} was denied",
        "Permit for a home (address not shown) was denied",
        "Permit for an address (not shown) was denied",
    ),
    (
        f"Permit for {M}, Unit 4B, was denied",
        f"Permit for a home in {AREA} was denied",
        "Permit for a home (address not shown) was denied",
        "Permit for an address (not shown) was denied",
    ),
    (
        f"Deck at {M} West was approved",
        f"Deck at a home in {AREA} was approved",
        "Deck at a home (address not shown) was approved",
        "Deck at an address (not shown) was approved",
    ),
    # an aside where no phrase fits, and inside brackets
    (
        f"Resolution 26-{M} passed",
        "Resolution 26 (address not shown) passed",
        "Resolution 26 (address not shown) passed",
        "Resolution 26 (address not shown) passed",
    ),
    (
        f"The Example Trust ({M}) was heard",
        f"The Example Trust (a home in {AREA}) was heard",
        "The Example Trust (address not shown) was heard",
        "The Example Trust (address not shown) was heard",
    ),
]


@pytest.mark.parametrize(("text", "area", "home", "unknown"), SENTENCES, ids=[s[0][:40] for s in SENTENCES])
def test_each_form_reads_as_a_sentence(text: str, area: str, home: str, unknown: str) -> None:
    assert address_in_words(text, IN_AREA) == area
    assert address_in_words(text, HOME) == home
    assert address_in_words(text) == unknown


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"Rezoning of {M} and {M}", "Rezoning of homes (addresses not shown)"),
        (f"Variances at {M}, {M}, and {M} were granted", "Variances at homes (addresses not shown) were granted"),
        (f"Fence at 12 and {M} approved", "Fence at homes (addresses not shown) approved"),
        (f"The structures at {M} and 14-{M} were removed", "The structures (addresses not shown) were removed"),
        (
            f"Deck at {M} was approved, and a shed at {M} was not",
            "Deck at a home (address not shown) was approved, and a shed at a home (address not shown) was not",
        ),
    ],
)
def test_several_addresses_never_get_one_area(text: str, said: str) -> None:
    assert address_in_words(text, IN_AREA) == said
    assert AREA not in address_in_words(text, IN_AREA)


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"Fence at {M} approved", f"Fence at an address in {AREA} approved"),
        (f"The property at {M} was rezoned.", f"The property in {AREA} was rezoned."),
        (f"{M} rezoning request denied", f"Rezoning request at an address in {AREA} denied"),
    ],
)
def test_it_is_called_a_home_only_when_the_record_calls_it_one(text: str, said: str) -> None:
    assert address_in_words(text, Home(AREA)) == said
    assert "a home" not in address_in_words(text, Home())


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"Pat E. asked for a variance at {M}.", f"A person asked for a variance at a home in {AREA}."),
        (f"[name] asked for a deck at {M}.", f"A person asked for a deck at a home in {AREA}."),
        (f"The board denied Pat E.'s fence at {M}.", f"The board denied a person's fence at a home in {AREA}."),
        (f"Pat E. special exception at {M} denied", f"A person's special exception at a home in {AREA} denied"),
        (f"Pat E. Variance at {M} Denied", f"A person's Variance at a home in {AREA} Denied"),
        (f"Pat E. of {M} spoke", f"A person from a home in {AREA} spoke"),
        (f"Pat E., {M}, spoke", f"A person from a home in {AREA}, spoke"),
        (f"Pat and Sam E. asked for a deck at {M}.", f"Two people asked for a deck at a home in {AREA}."),
        (f"Mr. E. asked for a deck at {M}.", f"A person asked for a deck at a home in {AREA}."),
        (f"The applicant, Pat E., asked for a deck at {M}.", f"The applicant asked for a deck at a home in {AREA}."),
        (f"Property owner Pat E. asked for a deck at {M}.", f"The property owner asked for a deck at a home in {AREA}."),
        (f"Deck at {M} opposed by Pat E. The board agreed.", f"Deck at a home in {AREA} opposed by a person. The board agreed."),
        (
            f"Pat E. asked for a fence at {M}; Lee F. opposed it. Pat E. replied.",
            f"A person asked for a fence at a home in {AREA}; another person opposed it. The person replied.",
        ),
    ],
)
def test_the_name_goes_where_the_area_is_shown(text: str, said: str) -> None:
    assert address_in_words(text, IN_AREA) == said


def test_the_area_goes_when_the_name_cant_be_taken_out() -> None:
    said = address_in_words(f"Pat E. Exampleson asked for a deck at {M}.", IN_AREA)
    assert said == "Pat E. Exampleson asked for a deck at a home (address not shown)."


def test_a_name_stays_when_no_area_is_shown() -> None:
    said = "Pat E. asked for a deck at a home (address not shown)."
    assert address_in_words(f"Pat E. asked for a deck at {M}.", HOME) == said


@pytest.mark.parametrize("text", ["Rezoning of Lot B. was approved", "Phase A. of the plan", "The council approved the budget."])
def test_a_letter_after_a_thing_is_no_name(text: str) -> None:
    assert without_names(text) == text


def test_the_decisions_other_texts_lose_the_name_too() -> None:
    assert without_names("Pat E. petitioned. Lee F. opposed. Pat E. left.") == (
        "A person petitioned. Another person opposed. The person left."
    )


def test_highlighting_stays_around_the_same_words() -> None:
    assert address_in_words(f"<mark>Fence</mark> at {M} denied", IN_AREA) == f"<mark>Fence</mark> at a home in {AREA} denied"
    assert address_in_words(f"Fence at <mark>{M}</mark> denied") == "Fence at <mark>an address (not shown)</mark> denied"


@pytest.mark.parametrize("text", ["", "The council approved the budget.", "Address removed from the list"])
def test_text_without_the_mark_is_untouched(text: str) -> None:
    assert address_in_words(text, IN_AREA) is text


def test_the_filter_and_the_words_together_leave_no_part_of_the_address() -> None:
    masked = default_redactor().redact("Council approves a fence at 1204 Example Oak Drive SW, despite an objection.")
    assert masked is not None and M in masked
    said = address_in_words(masked, IN_AREA)
    assert said == f"Council approves a fence at a home in {AREA}, despite an objection."


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (f"Fence at {M} 7800 South approved", f"Fence at a home in {AREA} approved"),
        (f"The parcel at {M} 53 E. was rezoned", f"The parcel in {AREA} was rezoned"),
        (f"Annexation of the lot at {M} 25.", f"Annexation of the lot in {AREA}."),
        (f"The lot at {M} 81 (Example Road) was annexed", f"The lot in {AREA} (Example Road) was annexed"),
        # a number that is not the street's stays
        (f"Demolition at {M} 30 days after notice", f"Demolition at a home in {AREA} 30 days after notice"),
        (f"Fence at {M} 5.5 feet high", f"Fence at a home in {AREA} 5.5 feet high"),
    ],
)
def test_the_rest_of_a_numbered_street_goes_with_the_address(text: str, said: str) -> None:
    assert address_in_words(text, IN_AREA) == said


def test_a_dollar_amount_is_not_a_house_number() -> None:
    redact = default_redactor().redact
    assert redact("Council approves $1,500 Example Oak Street repairs.") == "Council approves $1,500 Example Oak Street repairs."
    # a house number after the amount is still an address
    hidden = redact("Council approves a lien of $500 at 1204 Example Oak Street.")
    assert hidden == f"Council approves a lien of $500 at {M}."
    assert "1204" not in (redact("A fine on $500 1204 Example Oak Street was set.") or "")


def test_homes_are_read_in_one_query() -> None:
    asked: list[tuple[str, list[str]]] = []

    class Conn:
        async def fetch(self, sql: str, ids: list[str]) -> list[dict[str, str | None]]:
            asked.append((sql, ids))
            return [
                {"event_decision_id": "a", "area_name": AREA, "is_called_home": True},
                {"event_decision_id": "b", "area_name": None, "is_called_home": None},
            ]

    assert asyncio.run(load_homes(Conn(), ["b", "a", "a", "c"])) == {"a": Home(AREA, True), "b": Home(None, False)}
    assert asked == [(HOMES_SQL, ["a", "b", "c"])]
    assert asyncio.run(load_homes(Conn(), [])) == {}
    assert len(asked) == 1
