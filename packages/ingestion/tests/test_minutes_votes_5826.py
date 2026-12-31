"""Votes by name in a council's own scanned minutes (#5826). Made-up names; the shapes and the misread letters are real."""

from ingestion.meetings.minutes_votes import members_present, read_minutes_votes

HEAD = """MINUTE BOOK 95 100
EXAMPLE CITY COUNCIL
PRE-MEETING DISCUSSION
Present: Sam Q. "Sonny" Alder III, Council President
Absent: None
Ayes: Sam Q. Alder III
MINUTES OF THE REGULAR MEETING OF THE
CITY COUNCIL OF THE CITY OF EXAMPLE
Present: Sam Q. "Sonny" Alder III, Council President
Lee C. Birch, Council President Pro Tempore
Pat A. Cedar
Kim R. Dogwood
Jo L. Elm
Max L. Fir, Mayor
Absent: None
"""
CONSENT = """3. CONSENT AGENDA
2026-001 Authorize a vehicle purchase Exhibit 1
Thereupon, the foregoing minutes and resolutions (Nos. 2026-001 through
2026-004) were introduced and a motion for their immediate adoption made by Council Member Cedar.
Ayes: Sam Q. Alder, IIT
Pat A, Cedar
Lee C. Birch
Kim R. Dogwood
Jo L. Elm

Nays: None
Abstained: None
Council President Alder declared that said resolutions were adopted by a vote of S—0 and he signed the same.
"""
ORDINANCE = """6. CONSIDERATION: ORDINANCE (NO. 2192) LEVYING AN ADDITIONAL FEE FOR EACH
BUILDING PERMIT (EXHIBIT 9)
It was then moved by Council Member Birch that all rules and regulations which, unless suspended, would
prevent the immediate consideration of said ordinance be suspended. The motion was unanimously carried, as follows:
Ayes: Sam Q. Alder, [II
Pat A. Cedar
Lee C. Birch
Kim R. Dogwood
Jo L. Elm
Nays: None
Council President Alder declared the motion carried by a vote of 5-0.
Council President Alder then moved for the adoption of said ordinance. The motion was seconded.
Ayes: Sam Q. Alder, [I]
Lee C. Birch
Kim R. Dogwood
J:\\Minutes & Agendas\\Council\\2026\\20260126 Minutes.docx January 26, 2026
214 MINUTE BOOK 95
Jo L. Elm
Nays: Pat A. Cedar
Council President Alder declared that the ordinance is hereby adopted by a
vote of 4—1 and he signed the same.
"""
CLOSED = """9. EXECUTIVE SESSION AND ADJOURNMENT
Council President Alder made a motion that the City Council convenes in executive session.
Ayes: Sam Q. Alder III
Pat A. Cedar
Lee C. Birch
Kim R. Dogwood
Jo L. Elm
There being no further matters the meeting was adjourned.
"""


def test_each_member_is_read_with_the_split_and_across_a_page_break():
    consent, ordinance = read_minutes_votes(HEAD + CONSENT + ORDINANCE + CLOSED)
    assert (consent.title, consent.yes_count, consent.no_count) == ("Consent agenda (Nos. 2026-001 through 2026-004)", 5, 0)
    assert ordinance.title == "Ordinance (No. 2192) Levying an Additional Fee for Each Building Permit"
    assert (ordinance.result, ordinance.yes_count, ordinance.no_count) == ("passed", 4, 1)
    assert {v.official_name: v.vote for v in ordinance.votes} == {
        "Sam Q. Alder III": "yes", "Lee C. Birch": "yes", "Kim R. Dogwood": "yes", "Jo L. Elm": "yes", "Pat A. Cedar": "no",
    }  # fmt: skip


def test_an_abstention_is_kept_and_isnt_a_vote_either_way():
    text = CONSENT.replace("Jo L. Elm\n", "").replace("Abstained: None", "Abstained: Jo L. Elm").replace("S—0", "4-0")
    (item,) = read_minutes_votes(HEAD + text)
    assert (item.yes_count, item.no_count) == (4, 0)
    assert [v.official_name for v in item.votes if v.vote == "abstain"] == ["Jo L. Elm"]


def test_names_that_dont_add_up_to_the_stated_count_name_no_one():
    (item,) = read_minutes_votes(HEAD + CONSENT.replace("Kim R. Dogwood\n", ""))
    assert (item.result, item.names_known, item.votes, item.yes_count) == ("passed", False, (), None)


def test_without_a_stated_count_every_member_present_must_be_named():
    unstated = CONSENT.replace("adopted by a vote of S—0 and he signed the same", "adopted")
    assert read_minutes_votes(HEAD + unstated)[0].names_known
    assert not read_minutes_votes(HEAD + unstated.replace("Jo L. Elm\n", ""))[0].names_known


def test_a_name_that_isnt_on_the_list_of_members_is_never_kept():
    items = read_minutes_votes(HEAD + CONSENT.replace("Jo L. Elm", "Robin Resident"))
    assert all("Resident" not in v.official_name for i in items for v in i.votes)
    assert not items[0].names_known


def test_the_mayor_is_listed_but_is_not_a_council_member():
    council, mayor = members_present(HEAD.split("MINUTES OF THE")[1])
    assert council[0] == "Sam Q. Alder III" and len(council) == 5
    assert mayor == ["Max L. Fir"]


def test_other_documents_give_nothing():
    assert read_minutes_votes("") == []
    assert read_minutes_votes("AGENDA\n1. Call to order\nAyes: everyone") == []


def test_labels_and_numbers_on_a_line_of_their_own_read_the_same():
    """The same page, as Tesseract lays it out through PyMuPDF."""
    text = HEAD + CONSENT + ORDINANCE + CLOSED
    apart = (
        text.replace("Ayes: ", "Ayes:\n").replace("Nays: ", "Nays:\n").replace("Abstained: ", "Abstained:\n")
        .replace("Present: ", "Present:\n").replace("Absent: ", "Absent:\n").replace("3. CONSENT", "3.\nCONSENT")
        .replace("6. CONSID", "6.\nCONSID").replace("9. EXEC", "9.\nEXEC")
        .replace(" Minutes.docx January 26, 2026\n214 MINUTE BOOK 95", " Minutes.docx\nJanuary 26, 2026\n\nMINUTE BOOK 95\n214")
    )  # fmt: skip
    assert apart != text
    assert [(i.title, i.votes) for i in read_minutes_votes(apart)] == [(i.title, i.votes) for i in read_minutes_votes(text)]


def test_a_vote_under_no_heading_is_left_out():
    assert read_minutes_votes(HEAD + CONSENT.replace("3. CONSENT AGENDA\n", "")) == []
