"""Obituary privacy rules (#3240). Every notice here was written for these tests; none is copied from a real obituary,
and the people in them are made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.obituary import PrivacyFlag, RedactResult, redact


def kinds(r: RedactResult) -> set[str]:
    return {f.kind for f in r.flags}


# 1
def test_survivors_are_shortened_and_the_deceased_kept():
    r = redact(
        "Harold Benton Whitfield, 84, died peacefully on June 3, 2026. Harold is survived by his wife, Mary Smith, "
        "and his son, Thomas Whitfield.",
        "Harold Benton Whitfield",
    )
    assert "Harold Benton Whitfield, 84" in r.text
    assert "his wife, Mary S." in r.text
    assert "his son, Thomas W." in r.text
    assert "Mary Smith" not in r.text and "Thomas Whitfield" not in r.text
    assert r.flags == []


# 2
def test_deceased_short_form_and_nickname_are_kept():
    r = redact(
        'Robert "Bob" James Calloway passed away Tuesday. Robert Calloway taught shop for 30 years. '
        "He leaves his brother, Daniel Calloway.",
        "Robert James Calloway",
    )
    assert 'Robert "Bob" James Calloway passed away' in r.text
    assert "Robert Calloway taught" in r.text
    assert "his brother, Daniel C." in r.text


# 3
def test_grandchildren_list_becomes_a_count():
    r = redact(
        "Edna Price, 91, is survived by her daughter, Linda Marsh, and grandchildren Emma, Liam, Noah and Ava.",
        "Edna Price",
    )
    assert "four grandchildren" in r.text
    for child in ("Emma", "Liam", "Noah", "Ava"):
        assert child not in r.text
    assert "her daughter, Linda M." in r.text


# 4
def test_counted_grandchildren_keep_their_number_and_great_grandchildren_too():
    r = redact(
        "Walter Ruiz leaves five grandchildren, Sofia, Mateo (Jess), Lucas, Mia and Diego Ruiz; and two "
        "great-grandchildren, Leo and Zoe.",
        "Walter Ruiz",
    )
    assert "five grandchildren;" in r.text
    assert "two great-grandchildren." in r.text
    for child in ("Sofia", "Mateo", "Jess", "Lucas", "Mia", "Diego", "Leo", "Zoe"):
        assert child not in r.text


# 5
def test_a_single_named_grandchild():
    r = redact("Ruth Ames is survived by her granddaughter, Chloe Ames.", "Ruth Ames")
    assert r.text == "Ruth Ames is survived by her granddaughter."


# 6
def test_grant_hope_and_june_as_ordinary_words_and_as_names():
    r = redact(
        "Grant Holloway, 77, died June 3. He wrote the grant that built Hope Lutheran Church, never gave up hope, "
        "and served on the Grant County board. He leaves his sister, June Carter, and his friend Hope Daniels.",
        "Grant Holloway",
    )
    assert r.text.startswith("Grant Holloway, 77, died June 3.")
    assert "the grant that built Hope Lutheran Church" in r.text
    assert "never gave up hope" in r.text
    assert "Grant County board" in r.text
    assert "his sister, June C." in r.text
    assert "his friend Hope D." in r.text


# 7
def test_hyphenated_and_multi_part_surnames():
    r = redact(
        "Carmen Ortiz died at home. She is survived by her daughters, Maria De La Cruz and Ann Lee-Park, and her "
        "nephew Pieter van der Berg.",
        "Carmen Ortiz",
    )
    assert "Maria D." in r.text and "De La Cruz" not in r.text
    assert "Ann L." in r.text and "Lee-Park" not in r.text
    assert "Pieter V." in r.text and "van der Berg" not in r.text


# 8
def test_hyphenated_deceased_name_is_kept():
    r = redact(
        "Ana Lucia Reyes-Moreno, 66, of Mobile. Ana Reyes-Moreno loved her garden. Her husband, Luis Moreno, "
        "survives her.",
        "Ana Lucia Reyes-Moreno",
    )
    assert "Ana Lucia Reyes-Moreno, 66" in r.text
    assert "Ana Reyes-Moreno loved" in r.text
    assert "Her husband, Luis M." in r.text


# 9
def test_suffix_marks_a_different_person_than_the_deceased():
    r = redact(
        "Paul Grady Sr. died Friday. He leaves his son, Paul Grady Jr., and his wife of 50 years, Carol Grady.",
        "Paul Grady Sr.",
    )
    assert r.text.startswith("Paul Grady Sr. died Friday.")
    assert "his son, Paul G.," in r.text
    assert "Carol G." in r.text


# 10
def test_home_address_removed_and_venue_address_kept():
    r = redact(
        "Martha Lyle died at her home, 412 Elm Street, surrounded by family. A funeral service will be held at "
        "Grace Chapel, 18 Oak Avenue, at 10 a.m. Saturday.",
        "Martha Lyle",
    )
    assert "412 Elm Street" not in r.text
    assert "died at her home, surrounded by family" in r.text
    assert "Grace Chapel, 18 Oak Avenue" in r.text


# 11
def test_cause_of_death_is_flagged():
    r = redact(
        "After a long battle with cancer, Irene Watts, 58, died on Monday. She is survived by her son, Kyle Watts.",
        "Irene Watts",
    )
    assert "health" in kinds(r)
    assert "Kyle W." in r.text


# 12
def test_faith_tied_to_a_living_person_is_flagged_and_the_deceased_own_is_not():
    own = redact(
        "Lois Brandt was a lifelong member of First Baptist Church.", "Lois Brandt"
    )
    assert "religion" not in kinds(own)
    living = redact(
        "Lois Brandt died Sunday. Her daughter, Karen Fisk, is a deacon at First Baptist Church.",
        "Lois Brandt",
    )
    assert "religion" in kinds(living)
    assert all("Karen Fisk" not in f.excerpt for f in living.flags)


# 13
def test_a_named_minor_becomes_a_child_and_is_flagged():
    r = redact(
        "Dale Ferris is survived by his son, Evan Ferris, and his great-nephew Tyler Ferris (age 9).",
        "Dale Ferris",
    )
    assert "Tyler" not in r.text
    assert "a child (age 9)" in r.text
    assert "minor" in kinds(r)


# 14
def test_an_unknown_survivor_name_is_shortened_after_a_relationship_word():
    r = redact("Opal Hines leaves her husband, Xander Quill.", "Opal Hines")
    assert r.text == "Opal Hines leaves her husband, Xander Q."


# 15
def test_a_street_without_a_number_is_flagged():
    r = redact(
        "Vera Knox grew up on Magnolia Street in Selma. Her sister, Joan Knox, still lives there.",
        "Vera Knox",
    )
    assert "address" in kinds(r)
    assert "Joan K." in r.text


# 16
def test_predeceased_and_maiden_names():
    r = redact(
        "Betty (Jones) Albright, 88, was preceded in death by her husband, Frank Albright, and her brother, "
        "George Jones.",
        "Betty Albright",
    )
    assert "Betty (Jones) Albright, 88" in r.text
    assert "her husband, Frank A." in r.text
    assert "her brother, George J." in r.text


# 17
def test_couples_and_courtesy_titles():
    r = redact(
        "Nina Ford is survived by her children, Sarah and Mike Dunn, Peter Ford and his wife, Kim Ford.",
        "Nina Ford",
    )
    assert "Mike D." in r.text and "Peter F." in r.text and "Kim F." in r.text
    assert "Dunn" not in r.text and "Kim Ford" not in r.text


# 18
def test_places_and_organisations_after_a_given_name_are_kept():
    r = redact(
        "Arthur Penn worked at Johnson Funeral Home and retired from Jackson County. Memorials may be made to "
        "St. Jude Children's Research Hospital.",
        "Arthur Penn",
    )
    assert "Johnson Funeral Home" in r.text
    assert "Jackson County" in r.text
    assert "St. Jude Children's Research Hospital" in r.text


def test_the_flag_shape():
    f = PrivacyFlag("health", "x")
    assert f.kind == "health" and f.excerpt == "x"


@pytest.mark.parametrize("text", ["", "   ", "No names here at all."])
def test_empty_and_plain_text(text: str):
    r = redact(text, "Some One")
    assert r.flags == []
