"""Tests for llm.mentions.capacity (#3390): what a public speaker says they are, from their own words.

The sentences are written for the tests; none is quoted from a real meeting."""

from __future__ import annotations

import json
from pathlib import Path

from llm.claude.meeting_pass2 import NumberedTurn
from llm.mentions import capacity
from llm.mentions.capacity import CAPACITIES, capacities_in_text, speaker_capacities


def _caps(text: str) -> set[tuple[str, str | None]]:
    return {(c.capacity, c.org_name) for c in capacities_in_text(text)}


def test_homeowner_and_business_owner_gives_both() -> None:
    got = _caps(
        "Good evening. I'm a homeowner and a business owner here on the beach road."
    )
    assert ("business_owner", None) in got
    assert ("resident", None) in got


def test_lives_next_to_the_site_is_neighbor() -> None:
    assert _caps("I live right next to the proposed site.") == {("neighbor", None)}
    assert ("resident", None) in _caps(
        "I live on Bell Road, and have for twenty years."
    )


def test_owning_a_business() -> None:
    assert ("business_owner", None) in _caps("I own a small restaurant downtown.")
    assert ("business_owner", None) in _caps("I am the owner of Testville Hardware.")
    assert ("business_owner", None) not in _caps(
        "I am the owner of the property next door."
    )


def test_on_behalf_of_a_named_group_keeps_the_group() -> None:
    assert ("advocacy_group", "Testville River Alliance") in _caps(
        "I'm here on behalf of the Testville River Alliance, and we oppose this."
    )
    assert ("advocacy_group", "Friends of the Testville Library") in _caps(
        "I'm the president of Friends of the Testville Library."
    )


def test_on_behalf_of_myself_or_the_public_is_not_a_group() -> None:
    assert _caps("I'm speaking on behalf of myself tonight.") == set()
    assert _caps("I'm a member of the public.") == set()
    assert _caps("On behalf of my neighbors, thank you.") == set()


def test_applicant_and_developer() -> None:
    assert ("applicant", None) in _caps("I'm the attorney for the applicant.")
    assert ("applicant", None) in _caps("I'm the applicant, happy to answer questions.")
    assert ("developer", None) in _caps("I'm the engineer for the project.")
    assert not any(
        c == "advocacy_group" for c, _ in _caps("I'm here on behalf of the applicant.")
    )


def test_parent_keeps_nothing_about_the_child() -> None:
    got = capacities_in_text("As a parent, my kids go to Testville Elementary.")
    assert {c.capacity for c in got} == {"parent"}
    assert all(c.org_name is None for c in got)


def test_veteran_and_disabled_veteran_gives_veteran_only() -> None:
    assert _caps("As a veteran, I care about this.") == {("veteran", None)}
    assert _caps("I'm a disabled veteran.") == {("veteran", None)}
    assert _caps("I served in the Army for eight years.") == {("veteran", None)}
    assert _caps("The Veterans Park needs lights.") == set()


def test_pastor_or_patient_is_other_with_no_detail() -> None:
    for text in (
        "I'm the pastor at a church on Main Street.",
        "I'm a cancer patient at the hospital.",
    ):
        got = capacities_in_text(text)
        assert [(c.capacity, c.org_name) for c in got] == [("other", None)]


def test_no_self_statement_no_capacity() -> None:
    assert _caps("This data center will use too much water.") == set()
    assert _caps("My neighbor owns a business on Main Street.") == set()


def test_every_capacity_is_an_accepted_value() -> None:
    for c, _ in _caps(
        "I'm a homeowner, a business owner, a parent of two, a veteran, and the applicant."
    ):
        assert c in CAPACITIES


def _turn(i: int, speaker: str, role: str, text: str) -> NumberedTurn:
    return NumberedTurn(f"T{i}", i * 10, speaker, role, "-", text)


def test_only_public_turns_and_one_row_per_speaker_capacity() -> None:
    turns = [
        _turn(1, "s1:S1", "official", "As a business owner myself, I understand."),
        _turn(2, "s1:S2", "public", "I'm a homeowner and a business owner."),
        _turn(3, "s1:S2", "public", "Again, as a business owner I worry."),
        _turn(4, "s1:S3", "public", "I'm a disabled veteran and a pastor."),
        _turn(5, "s1:S4", "public", "I'm a patient at the clinic."),
        _turn(6, "s1:S4", "public", "I live in the north end."),
    ]
    rows = speaker_capacities(turns)
    got = {(r["speaker_label"], r["speaker_capacity"]) for r in rows}
    assert ("s1:S1", "business_owner") not in got  # officials are not public speakers
    assert ("s1:S2", "business_owner") in got and ("s1:S2", "resident") in got
    assert [
        r["evidence_turn_id"]
        for r in rows
        if r["speaker_label"] == "s1:S2" and r["speaker_capacity"] == "business_owner"
    ] == ["T2"]
    assert ("s1:S3", "veteran") in got and ("s1:S3", "other") not in got
    assert ("s1:S4", "resident") in got and (
        "s1:S4",
        "other",
    ) not in got  # other dropped beside a real capacity
    assert all("text" not in r for r in rows)  # no verbatim words are written


def test_writes_capacity_json(tmp_path: Path) -> None:
    folder = tmp_path / "vid123"
    folder.mkdir()
    (folder / "transcribe-20261201T000000Z.txt").write_text(
        "5 | s1:S1 | official | Mayor T. | Next speaker please.\n"
        "12 | s1:S2 | public | - | I'm here on behalf of the Testville River Alliance.\n",
        encoding="utf-8",
    )
    assert capacity.run([folder]) == 1
    doc = json.loads((folder / "capacity.json").read_text(encoding="utf-8"))
    assert doc["video_id"] == "vid123" and doc["version"] == capacity.VERSION
    assert doc["capacities"] == [
        {
            "speaker_label": "s1:S2",
            "speaker_capacity": "advocacy_group",
            "speaker_org_name": "Testville River Alliance",
            "evidence_turn_id": "T2",
            "start_seconds": 12,
            "rule": "rep:group",
        }
    ]


def test_named_local_business_and_representative_roles() -> None:
    assert ("business_owner", "Joe's Hardware") in _caps(
        "I'm the owner of Joe's Hardware on Main Street."
    )
    assert ("business_owner", "Main Street Coffee") in _caps(
        "I own Main Street Coffee and I support the crosswalk."
    )
    assert ("advocacy_group", "Flock Safety") in _caps(
        "I am representing Flock Safety tonight."
    )
    assert ("advocacy_group", "Tuscaloosa Chamber of Commerce") in _caps(
        "I'm with the Tuscaloosa Chamber of Commerce."
    )
    assert ("applicant", "Oak Ridge Builders LLC") in _caps(
        "I'm the attorney for Oak Ridge Builders LLC, the applicant."
    )
    assert ("developer", "Riverfront Development Group") in _caps(
        "I'm the engineer for the project, representing Riverfront Development Group."
    )
    # Private residents speaking for themselves get NO organization attached.
    for text in (
        "I own a home on Elm Street.",
        "I live next to Walmart.",
        "I'm a resident of this neighborhood.",
        "I own the Property next door.",
        "I'm here at First Baptist Church.",
        "I'm at Memorial Hospital.",
    ):
        assert all(c.org_name is None for c in capacities_in_text(text)), text
    # Multi-word orgs starting with generic nouns stay allowed.
    assert ("advocacy_group", "Home Builders Association") in _caps(
        "I'm representing the Home Builders Association."
    )
    # Content safety (#4997) and bracket redaction: excluded before serving.
    assert all(
        c.org_name is None
        for c in capacities_in_text("I'm representing [name] Hardware LLC.")
    )
    assert all(
        c.org_name is None
        for c in capacities_in_text("I'm representing Free Crypto Scam LLC.")
    )
