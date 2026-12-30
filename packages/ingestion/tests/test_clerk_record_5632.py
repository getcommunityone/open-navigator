"""Votes by name in a clerk's meeting record (#5632). Every name, address and item here is made up."""

from __future__ import annotations

import pytest
from ingestion.meetings.clerk_record import read_clerk_record

HEAD = """TESTVILLE CITY COUNCIL MEETING SYNOPSIS 
Tuesday, March 3, 2026 
 
CONVENED:  5:00 p.m.   
 
MEMBERS PRESENT 
Mayor Pat Mayorson 
President Pro Tem Alder 
Councilmembers Birch, Cedar, Dogwood and Elm 
 
ABSENT 
Councilmember Fir  
District 3 – VACANT  
 
BUSINESS CONDUCTED:  All votes are unanimous unless otherwise indicated. 
 
"""
TAIL = """
ADJOURNED 5:31 p.m. (A/B)   
 
Following each item of business are the initials of the Councilmember who introduced the item and the Councilmember 
who seconded the matter: A-Alder, B-Birch. Only “No” votes are distinguished."""


def read(body: str, head: str = HEAD, tail: str = TAIL):
    return read_clerk_record(head + body + tail)


def votes(item) -> dict[str, str]:
    return {v.official_name: v.vote for v in item.votes}


def test_unanimous_item_names_the_members_present_and_never_the_mayor_or_the_absent():
    [item] = read(
        "Authorized a contract with Test Works, Inc.; total: $5.00 (OCA-26-0001). (A/B) \n"
    )
    assert votes(item) == {
        n: "yes" for n in ("Alder", "Birch", "Cedar", "Dogwood", "Elm")
    }
    assert item.title == "Authorized a contract with Test Works, Inc.; total: $5.00"
    assert (item.result, item.yes_count, item.no_count, item.names_known) == (
        "passed",
        5,
        0,
        True,
    )


@pytest.mark.parametrize(
    "said",
    [
        "(A/B; Councilmembers Cedar and Elm voted no; The applicant was present.)",
        "(A/B: Cedar and Elm voted NO)",
        "(A/B, Councilmembers Cedar and Elm voted no; The applicant was \npresent.)",
    ],
)
def test_members_named_as_voting_no_are_the_only_ones_who_did(said):
    [item] = read(f"Adopted Ordinance No. 1 about test cameras. {said} \n")
    assert votes(item) == {
        "Alder": "yes",
        "Birch": "yes",
        "Cedar": "no",
        "Dogwood": "yes",
        "Elm": "no",
    }
    assert (item.yes_count, item.no_count) == (3, 2)


def test_the_mayor_counts_only_when_the_record_names_the_mayors_vote():
    [item] = read("Adopted a test rule. (A/B: Cedar, Elm and Mayor voted NO) \n")
    assert votes(item)["Mayor Pat Mayorson"] == "no"
    assert (item.yes_count, item.no_count) == (3, 3)


def test_all_present_voted_no_on_a_denied_item():
    [item] = read(
        "Denied the test license at 1 Test Lane. (A/B; ALL MEMBERS PRESENT VOTED NO; Staff gave a report.) \n"
    )
    assert set(votes(item).values()) == {"no"} and len(item.votes) == 5
    assert (item.result, item.yes_count, item.no_count) == ("failed", 0, 5)


def test_denied_with_no_word_on_who_voted_which_way_names_no_one():
    [item] = read(
        "Denied ordering demolition of the test shed. (A/B; Staff gave a report.) \n"
    )
    assert item.votes == () and item.names_known is False
    assert (item.result, item.yes_count, item.no_count) == ("failed", None, None)


@pytest.mark.parametrize(
    "odd",
    [
        "Birch abstained",
        "Birch recused himself",
        "Rowan voted no",
        "vote 3-2",
        "Birch opposed",
    ],
)
def test_a_vote_the_rules_cannot_read_names_no_one(odd):
    [item] = read(f"Adopted a test rule. (A/B; {odd}) \n")
    assert item.votes == () and item.names_known is False


def test_people_who_spoke_for_or_against_are_not_votes():
    [item] = read(
        "Adopted a test rule. (A/B; No one spoke in favor of or opposition to the rezoning. Two residents opposed the rezoning.) \n"
    )
    assert item.no_count == 0 and item.names_known


def test_leaving_and_arriving():
    items = read(
        "Authorized item one. (A/B) \n \nCouncilmember Cedar exited the meeting at 5:06 p.m. \n \n"
        "Authorized item two. (A/B) \n \nCouncilmember Fir entered the meeting at 5:10 p.m. \n \nAuthorized item three. (A/B) \n"
    )
    assert [("Cedar" in votes(i), "Fir" in votes(i)) for i in items] == [
        (True, False),
        (False, False),
        (False, True),
    ]


def test_a_member_who_stepped_out_and_came_back_gets_no_vote_after_that():
    # The record doesn't say which items they missed.
    items = read(
        "Authorized item one. (A/B) \n \nCouncilmember Cedar exited the meeting at 5:06 p.m. and returned at 5:09 p.m. \n \n"
        "Authorized item two. (A/B) \n"
    )
    assert ["Cedar" in votes(i) for i in items] == [True, False]


def test_a_member_listed_present_who_came_late_has_no_vote_before_that():
    items = read(
        "Authorized item one. (A/B) \n \nCouncilmember Elm entered the meeting at 5:10 p.m. \n \nAuthorized item two. (A/B) \n"
    )
    assert ["Elm" in votes(i) for i in items] == [False, True]


def test_an_item_split_by_a_page_break_is_one_item():
    [item] = read(
        "Authorized a test agreement for the first \n \n\nMarch 3, 2026, City Council Meeting Synopsis    2 \n \n"
        "and second test streets (OCA-26-0002). (B/A) \n"
    )
    assert (
        item.title
        == "Authorized a test agreement for the first and second test streets"
    )


def test_an_item_with_its_vote_on_a_later_line():
    [item] = read(
        "Approving the test application at Test Hall: (Staff gave departmental reports. No one spoke in favor of or in \n"
        "opposition to the application.) \n \n26-148  \nTest License (A/B) \n"
    )
    assert item.title == "Approving the test application at Test Hall"
    assert item.names_known


def test_tabled_and_failed_introduction():
    items = read(
        "Tabled for 60 days ordering demolition of the test shed (tabled on 1-1-26). (A/B; Staff.) \n \n"
        "Failed introduction: ordinance amending a test section. (A/B; Cedar, Dogwood and Elm voted no) \n"
    )
    assert [i.result for i in items] == ["tabled", "failed"]
    assert items[0].yes_count == 5 and (items[1].yes_count, items[1].no_count) == (2, 3)


def test_introduced_and_adopted_the_same_night():
    [item] = read(
        "Adopted Ordinance No. 9 on test animals (intro: A/B; unanimous: B/A) \n"
    )
    assert (
        item.title == "Adopted Ordinance No. 9 on test animals" and item.yes_count == 5
    )


def test_text_with_no_vote_on_it_is_not_an_item():
    assert (
        read(
            "PUBLIC HEARINGS \n \nPat Tester presented a test award. \n \nThe Council returned to the regular agenda. \n"
        )
        == []
    )


def test_a_record_that_does_not_say_votes_are_unanimous_is_not_read():
    head = HEAD.replace("All votes are unanimous unless otherwise indicated.", "")
    assert read("Authorized item one. (A/B) \n", head=head) == []
    assert (
        read_clerk_record("") == [] and read_clerk_record("Some other document") == []
    )


def test_items_keep_their_place_in_the_record():
    items = read("Authorized item one. (A/B) \n \nAuthorized item two. (B/A) \n")
    assert [i.item_key for i in items] == ["001", "002"]


def test_two_members_printed_without_a_comma_are_two_members():
    head = HEAD.replace(
        "Councilmembers Birch, Cedar, Dogwood and Elm",
        "Councilmembers Birch, Cedar Dogwood and Elm",
    )
    tail = TAIL.replace(
        "A-Alder, B-Birch.", "A-Alder, B-Birch, C- Cedar , DD- Dogwood, E-Elm."
    )
    [item] = read("Authorized item one. (A/B) \n", head=head, tail=tail)
    assert sorted(votes(item)) == ["Alder", "Birch", "Cedar", "Dogwood", "Elm"]


KEYED = TAIL.replace(
    "A-Alder, B-Birch.", "A-Alder, B-Birch, C- Cedar , DD- Dogwood, E-Elm."
)


def test_words_outside_the_items_own_brackets_never_decide_its_vote():
    items = read(
        "Approved minutes of previous meeting (A/B) \nMayor Mayorson said that in 1901 all present voted no. \n"
    )
    assert (items[0].yes_count, items[0].no_count) == (5, 0)


def test_items_printed_with_no_blank_line_between_them():
    items = read(
        "CONSENT AGENDA \nAuthorized a test contract with One, Inc. and \nAuthorized rebid (OCA-26-0001). (A/B) \n"
        "Authorized a test contract with Two, Inc.; total: \n$5.00 (OCA-26-0002). (B/A; Cedar voted no) \nPUBLIC HEARINGS \n"
        "Set the date for a test hearing. (A/B) \n"
    )
    assert [i.title for i in items] == [
        "Authorized a test contract with One, Inc. and Authorized rebid",
        "Authorized a test contract with Two, Inc.; total: $5.00",
        "Set the date for a test hearing",
    ]
    assert [i.no_count for i in items] == [0, 1, 0]


def test_no_votes_given_as_initials():
    [item] = read(
        "Denied test zoning no. 4. (A/C; B, C, DD, E- NO ; Staff gave a report.) \n",
        tail=KEYED,
    )
    assert votes(item) == {
        "Alder": "yes",
        "Birch": "no",
        "Cedar": "no",
        "Dogwood": "no",
        "Elm": "no",
    }
    assert (item.result, item.yes_count, item.no_count) == ("failed", 1, 4)


def test_initials_the_record_has_no_key_for_name_no_one():
    [item] = read("Denied test zoning no. 4. (A/C; B, ZZ- NO) \n", tail=KEYED)
    assert item.votes == () and not item.names_known


@pytest.mark.parametrize("said", ["B&C- NO", "B & C-NO", "B, C- NO", "B and C- NO"])
def test_initials_joined_any_way_are_all_read(said):
    [item] = read(f"Adopted a test rule. (A/B; {said}; Staff.) \n", tail=KEYED)
    assert [n for n, v in votes(item).items() if v == "no"] == ["Birch", "Cedar"]


@pytest.mark.parametrize("said", ["B/C- NO", "B- NO; C- NO", "Birch NO", "B+C- NO"])
def test_a_no_the_rules_did_not_use_names_no_one(said):
    [item] = read(f"Adopted a test rule. (A/B; {said}; Staff.) \n", tail=KEYED)
    assert item.votes == () and not item.names_known


def test_the_title_leaves_out_who_owns_the_land_and_the_text_keeps_it():
    [item] = read(
        "Adopted Ordinance No. 7 annexing test land; (Owners: Pat Tester)(Petitioner: Sam Sample) (AN-04-26/OCA-26-0009) (A/B) \n"
    )
    assert item.title == "Adopted Ordinance No. 7 annexing test land"
    assert "Pat Tester" in item.text


def test_dbt_makes_the_same_two_tables():
    import re
    from pathlib import Path

    from ingestion.meetings import clerk_record, roll_call

    macro = (
        Path(__file__).parents[3]
        / "dbt_project/macros/ensure_meeting_roll_call_tables.sql"
    ).read_text()

    def columns(ddl: str) -> list[str]:
        body = ddl[ddl.index("(\n") + 2 :]
        return [
            re.sub(r"\s+", " ", ln.strip().rstrip(",")).lower()
            for ln in body.splitlines()
            if ln.strip() not in ("", ")")
        ]

    made = [
        columns("(\n" + part.split("(\n", 1)[1].split("\n)")[0])
        for part in macro.split("create table if not exists")[1:]
    ]
    assert made == [columns(clerk_record.ITEM_DDL), columns(roll_call.DDL)]


@pytest.mark.parametrize(
    ("printed", "title"),
    [
        (
            "Denied zoning amendment no. 4 rezoning approximately 0.2 acres located at 18th Street from MR-1 to SFR-5; Pat Sample",
            "Denied zoning amendment no. 4 rezoning approximately 0.2 acres located at 18th Street from MR-1 to SFR-5",
        ),
        (
            "Introduced zoning amendment no. 5 rezoning 0.2 acres at and around 12 Samplebrook from SFR-2 to GC ; Pat Sample/Test Group, LLC",
            "Introduced zoning amendment no. 5 rezoning 0.2 acres at and around Samplebrook from SFR-2 to GC",
        ),
        (
            "Introduced zoning amendment no. 6 rezoning 0.4 acres at and around 8th Street and 802 – Sample Avenue from D to DP; Test Group, LLC",
            "Introduced zoning amendment no. 6 rezoning 0.4 acres at and around 8th Street and Sample Avenue from D to DP",
        ),
        (
            "Authorized a test sidewalk contract; total: $1,000.00",
            "Authorized a test sidewalk contract; total: $1,000.00",
        ),
    ],
)
def test_a_rezoning_title_leaves_out_who_applied_and_the_house_number(printed, title):
    [item] = read(f"{printed}. (A/B; No one spoke in favor of or opposition to the item.) \n")
    assert item.title == title
    assert printed.split(";")[-1].strip() in item.text
