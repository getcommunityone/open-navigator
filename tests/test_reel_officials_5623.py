"""Who took part in a meeting's decisions, for the Officials picture of the Topic map (#5623). Every name is made up."""

from __future__ import annotations

import pytest

from api.reel_officials import Official, officials_in_meeting

TOWN = "Testville"


def _meeting(*decisions: list[str], roster=()) -> list[list[Official]]:
    return officials_in_meeting([(None, d) for d in decisions], TOWN, roster)


def _heard(name: str, role: str = "Council member") -> Official:
    return Official(name, role, heard=True)


def test_close_spellings_of_one_surname_are_one_person_under_the_commonest() -> None:
    got = _meeting(
        ["zandovar_council_member_testville"],
        ["council_member_zandovar_testville_5300000"],
        ["ann_zandovars_councilmember_testville"],
        ["zandofar_councilwoman_testville"],
    )
    assert got == [[_heard("Zandovar")]] * 4


def test_the_head_of_the_council_and_the_member_of_that_name_are_one_person() -> None:
    got = _meeting(["zandovar_council_president_testville"], ["zandovar_council_member_testville"])
    assert got == [[_heard("Zandovar", "Council president")]] * 2


def test_two_people_are_never_made_one() -> None:
    # Another first name, another office that isn't of the council, and two spellings side by side on one decision.
    got = _meeting(
        ["ann_zandovar_council_member_testville", "wilbert_zandovar_council_member_testville", "zandovar_city_manager_testville"],
        # Which of the two? The office alone.
        ["zandovar_council_member_testville"],
        ["pellinor_council_member_testville", "pellinar_council_member_testville"],
    )
    assert got[0] == [_heard("Zandovar", "City manager"), _heard("A. Zandovar"), _heard("W. Zandovar")]
    assert got[1] == [Official(None, "Council member")]
    assert got[2] == [_heard("Pellinar"), _heard("Pellinor")]


def test_the_s_of_a_possessive_goes_when_nearly_every_name_has_one() -> None:
    names = ["zandovars", "pellinors", "quillots", "brastows", "vextons"]
    got = _meeting([f"{n}_councilmember_testville" for n in names])
    assert [o.name for o in got[0]] == ["Brastow", "Pellinor", "Quillot", "Vexton", "Zandovar"]
    # One name with an s keeps it.
    assert _meeting(["zandovars_councilmember_testville", "quillot_councilmember_testville"])[0][1].name == "Zandovars"


@pytest.mark.parametrize(
    "slug",
    [
        "council_member_testville",
        "unknown_council_member_testville",
        "council_member_2_springfield",
        # An ordinary word, a first name alone, a form of address, initials.
        "pressure_councilor_testville",
        "mike_councilmember_testville",
        "madam_president_council_member_testville",
        "cj_councilmember_testville",
        # A place, not a person.
        "council_member_springfield_city_council",
        "council_member_springfield_georgia",
        "council_member_city_of_springfield",
        # More words than a name has.
        "sam_said_they_later_were_council_member",
    ],
)
def test_the_office_stands_alone_when_nothing_solid_was_heard(slug) -> None:
    assert _meeting([slug]) == [[Official(None, "Council member")]]


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("council_member_coach_zandovar_testville", _heard("Zandovar")),
        ("mr_zandovar_select_board_member_testville", _heard("Zandovar", "Select board member")),
        ("mr_o_zandovar_select_board_testville", _heard("Ozandovar", "Select board member")),
        ("zandovar_ann_city_manager_testville", _heard("Zandovar", "City manager")),
        ("ann_mczandovar_city_manager_testville", _heard("McZandovar", "City manager")),
        # A surname that is also a word.
        ("council_member_green_testville", _heard("Green")),
        # A chair is named only when the record says of which public body.
        ("ann_zandovar_chair_planning_commission_testville", _heard("Zandovar", "Chair")),
        ("ann_zandovar_landmarks_committee_chair_testville", _heard("Zandovar", "Chair")),
        ("ann_zandovar_chair_testville", Official(None, "Chair")),
        ("zandovar_supervisor_testville", Official(None, "Supervisor")),
        ("supervisor_zandovar_test_county_board", _heard("Zandovar", "Supervisor")),
    ],
)
def test_what_a_heard_name_becomes(slug, expected) -> None:
    assert _meeting([slug]) == [[expected]]


def test_a_misheard_name_joins_the_person_heard_clearly_elsewhere() -> None:
    # Two ordinary words that together sound like the surname, and a first name whose owner is known.
    got = _meeting(["ann_forbeck_councilor_testville"], ["for_back_councilor_testville"], ["ann_councilor_testville"])
    assert got == [[_heard("Forbeck")]] * 3


def test_the_place_other_records_name_is_not_a_surname() -> None:
    got = _meeting(["ann_zandovar_city_manager_springfield"], ["mayor_springfield"])
    assert got == [[_heard("Zandovar", "City manager")], [Official(None, "Mayor")]]


def test_nobody_without_a_public_office_is_ever_named() -> None:
    slugs = ["ann_zandovar_resident_testville", "ken_and_ann_zandovar_residents_testville", "zandovar_testville", "former_mayor_zandovar",
             "zandovar_candidate_mayor", "student_council_president_zandovar", "ann_zandovar_mayors_wife", "ann_zandovar_chair_garden_club"]  # fmt: skip
    assert _meeting(slugs) == [[]]
