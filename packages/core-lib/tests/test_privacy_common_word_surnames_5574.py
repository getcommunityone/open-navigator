"""Surnames that are common words, or that end a place's name (#5574): "Susan Hall", "Mary Lane". Every person is made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.names import _SURNAMES_MOSTLY_PEOPLE, _SURNAMES_MOSTLY_PLACES, default_redactor

REDACT = default_redactor().redact


@pytest.mark.parametrize("last", sorted(_SURNAMES_MOSTLY_PEOPLE))
def test_a_surname_that_is_mostly_a_persons_is_shortened(last: str) -> None:
    name, short = f"Susan {last.title()}", f"Susan {last[0].upper()}."
    for before, after in (
        ("", " spoke against the item."), ("- **", "** (resident of ward two)"), ("Comments from Ann Quenby, ", " and Tom Doe."),
        ("The board thanked ", " for her work."), ("Motion by ", ", seconded by all."),
    ):
        out = REDACT(before + name + after) or ""
        assert name not in out and short.rstrip(".") + "." in out, out


@pytest.mark.parametrize("last", sorted(_SURNAMES_MOSTLY_PLACES))
def test_a_surname_that_is_mostly_a_places_needs_the_text_to_say_it_is_a_person(last: str) -> None:
    name, short = f"Susan {last.title()}", f"Susan {last[0].upper()}."
    assert REDACT(f"{name} spoke against the item.") == f"{short} spoke against the item."
    assert REDACT(f"My name is {name} and I live here.") == f"My name is {short} and I live here."
    assert REDACT(f"Applicant {name}, for a fence") == f"Applicant {short}, for a fence"
    assert REDACT(f"Repairs on {name} approved") == f"Repairs on {name} approved"
    assert REDACT(f"{name} closure tabled") == f"{name} closure tabled"


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Mr. Hall asked about parking.", "Mr. H. asked about parking."),
        ("Ms. Church said no.", "Ms. C. said no."),
        ("Mrs. Susan Lane objected.", "Mrs. Susan L. objected."),
        ("Susan J. Hall asked.", "Susan H. asked."),
        ("Ruth Ann Hall presented a plan.", "Ruth H. presented a plan."),
        ("Susan Hall Quenby asked.", "Susan Q. asked."),
        ("Susan Hall's letter was read.", "Susan H.'s letter was read."),
        ("my name is susan hall and i live here", "my name is Susan H. and i live here"),
        ("my name is susan long i live here", "my name is Susan L. i live here"),
        ("Tom Mills, Bob Fields and Ann Banks asked.", "Tom M., Bob F. and Ann B. asked."),
        ("Susan Hall Variance Approved", "Susan H. Variance Approved"),
        ("Ann Good Quenby asked.", "Ann Q. asked."),
        ("ZBA 12-26 Susan Hall variance", "ZBA 12-26 Susan H. variance"),
        ("Mark Wood asked about parking.", "Mark W. asked about parking."),
        ("Case 12-26 Susan Quenby variance", "Case 12-26 Susan Q. variance"),
        ("ZBA 12-26, Mary Lane: fence", "ZBA 12-26, Mary L.: fence"),
        ("- **Zork Quenby** (resident): opposed the item", "- **Zork Q.** (resident): opposed the item"),
        ("- **Zork Ann Quenby** (Ward 2 resident): opposed", "- **Zork Q.** (Ward 2 resident): opposed"),
    ],
)
def test_the_same_in_every_shape(text: str, want: str) -> None:
    assert REDACT(text) == want


@pytest.mark.parametrize(
    "text",
    [
        "Upcoming exhibits at Colton Hall", "The event at Curtis Hall is free", "Accept grant for Lincoln Park playground",
        "Houston Parks and Recreation Department", "Franklin Street closure approved", "Improvements at Laurel Fields",
        "India Day Parade", "Family Day Homes", "the Edward Waters University track", "Lee Law Firm", "Family Law update",
        "Rosa Parks", "Rosa Parks Place apartments", "Lake Mills downtown plan", "Grace Church requested a permit",
        "Colton Hall Museum opens", "The Bud Long Pool reopens", "Taft Mills Group update", "my name is susan good evening",
        "Power Plant upgrade", "Mark Street", "the Mark Hall gym", "**Franklin Street** (Phase 2)",
        "**Quenby Farms** (resident program)", "St. Paul Parks and Recreation", "Family Court scanner", "Case 24-10 Highland Park rezoning",
        "Laurel Fields Irrigation", "Colton Hall Art Exhibits", "Colton Hall has returned", "Tracy Towers redevelopment",
        "St. John Towers redevelopment", "Lincoln Day", "known as ADA Day", "Proclaiming Susan Quenby Day",
        "**Shauna Quenby Day (Item 31)**", "**Shauna Anderson Day (Item 31)**", "HOLIDAY-JOHN LEWIS DAY",
    ],
)
def test_places_and_things_stay(text: str) -> None:
    assert REDACT(text) == text


def test_an_official_with_such_a_surname_is_kept() -> None:
    for text in ("Susan Hall presented a plan.", "Motion by Susan Hall to approve.", "Mr. Hall moved to approve."):
        assert default_redactor().redact(text, official_names={"susan hall"}) == text
    assert REDACT("Mayor Susan Hall spoke.") == "Mayor Susan Hall spoke."


def test_a_school_board_masks_such_a_name() -> None:
    for last in sorted(_SURNAMES_MOSTLY_PEOPLE | _SURNAMES_MOSTLY_PLACES):
        assert REDACT(f"Emily {last.title()} won the spelling bee.", school=True) == "[name] won the spelling bee."
    assert REDACT("Repairs at Emily Park approved", school=True) == "Repairs at Emily Park approved"
