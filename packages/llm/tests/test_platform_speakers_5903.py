"""Names for lettered voices (#5903): officials in full, residents "First L.", students never. Every name is made up."""

from __future__ import annotations

import pytest
from llm.openpublica.speaker_names.choose import Name
from llm.openpublica.speaker_names.rules import Lists, Meeting
from llm.platform_speakers.agenda_officials import Official, agenda_officials
from llm.platform_speakers.naming import (
    VoiceName,
    letters,
    match_official,
    name_place,
    turns_of,
)
from llm.platform_speakers.run import first_heard

AGENDA = """Council Meeting
Agenda
November 9, 2026 6:00 PM

SAMPLETON
CITY COUNCIL
Vacant
Mayor at Large
Mayor Pro Tem Elmer Alvarez
Council District 5
Councilmember LaTanya Holt
Council District 1
  Councilmember Kyle D. Reedy, Sr.
Council District 3

CITY MANAGER
Shona Edmunds
INTERIM CITY CLERK
Marla Eakins
CITY ATTORNEY
Quinn G. Wexler

SAMPLETON CITY HALL
4640 NORTH MAIN BLVD.
CALL TO ORDER
Councilmember Not Listed
"""


def test_the_agendas_first_page_gives_the_council_and_staff():
    assert {o.full_name: (o.title, o.is_elected) for o in agenda_officials(AGENDA)} == {
        "Elmer Alvarez": ("Mayor Pro Tem, District 5", True),
        "LaTanya Holt": ("Councilmember, District 1", True),
        "Kyle D. Reedy, Sr.": ("Councilmember, District 3", True),
        "Shona Edmunds": ("City Manager", False),
        "Marla Eakins": ("Interim City Clerk", False),
        "Quinn G. Wexler": ("City Attorney", False),
    }


def test_a_mayor_above_the_title_and_names_before_titles():
    found = agenda_officials("CITY COUNCIL\nAnton S. Ferris\nMayor at Large\nAnn Leeds, Council Member\nTom Woods - City Clerk\nCALL TO ORDER")
    assert [(o.full_name, o.title) for o in found] == [
        ("Anton S. Ferris", "Mayor at Large"), ("Ann Leeds", "Council Member"), ("Tom Woods", "City Clerk")]


@pytest.mark.parametrize("text", ["", "AGENDA\nCALL TO ORDER\nMayor Ann Leeds", "Mayor Ann Leeds\nCouncilmember Tom Woods\nCALL TO ORDER"])
def test_no_list_or_too_short_a_list_gives_nobody(text):
    assert agenda_officials(text) == []


LIST = agenda_officials(AGENDA)


def _name(first, last, role="official"):
    return Name(0, first, last, role, "called", "", "rule", "A")


def test_an_official_must_be_on_this_meetings_agenda():
    assert match_official(_name("Elmer", "Alvarez"), LIST).full_name == "Elmer Alvarez"
    assert match_official(_name(None, "Alvarez"), LIST).full_name == "Elmer Alvarez"
    assert match_official(_name("Elmer", "Alvarez"), []) is None
    assert match_official(_name("Bruno", "Alvarez"), LIST) is None, "another person with the same surname"


def test_a_residents_surname_alone_never_becomes_an_official():
    assert match_official(_name(None, "Alvarez", "public"), LIST) is None


def test_a_first_name_must_be_the_same_name_not_a_similar_sound():
    listed = [Official("Yolanda Holt", "Councilmember, District 4", True), Official("Elton Leeds", "Mayor", True)]
    assert match_official(_name("Rosalba", "Holt", "public"), listed) is None
    assert match_official(_name("Elton", "Holt", "public"), listed) is None
    # The chair says "Elton Leeds" and then "Holt": the first name is borrowed, and only this voice is an official.
    assert match_official(_name("Elton", "Holt"), listed).full_name == "Yolanda Holt"
    assert match_official(_name("Marcus", "Holt"), listed) is None


def test_two_people_with_one_surname_are_not_guessed():
    twins = [*LIST, Official("Rosa Alvarez", "Councilmember, District 2", True)]
    assert match_official(_name(None, "Alvarez"), twins) is None
    assert match_official(_name("Rosa", "Alvarez"), twins).title == "Councilmember, District 2"


def test_what_is_shown():
    def shown(first, last, official=None):
        return VoiceName("A", first, last, "public", "my_name", 100, official).display

    assert shown("Portia", "Clarkson") == "Portia C."
    assert shown(None, "Clarkson") is None, "a surname alone is not shown"
    assert shown(None, "Reedy", LIST[2]) == "Kyle D. Reedy, Sr."


def _cue(start, speaker, text):
    return {"start": start, "duration": 5.0, "text": text, "speaker": speaker}


CUES = [
    _cue(0, "B", "I call this meeting to order. Councilmember Holt, you have the floor."),
    _cue(9, "A", "Thank you, Mayor Pro Tem. I want to talk about the park and the new lights we asked for last month, "
                 "because the people in my district have waited a long time and I would like a date for the work."),
    _cue(30, "B", "Thank you, Councilmember Holt. Next speaker, please."),
    _cue(40, "AA", "Good evening. My name is Portia Clarkson and I live on the west side. I am here about the traffic on our "
                   "street, which has been bad since the school opened, and I ask you to look at a stop sign there."),
    _cue(60, "C", "Hi, my name is Milo Trent and I am in the ninth grade at the high school. I want to ask the council to "
                  "keep the skate park open later in the summer, because my friends and I go there every single day."),
]


def test_letters_keep_their_order_and_first_second():
    assert letters(CUES) == {"A": 0, "B": 1, "C": 2, "AA": 3}
    assert first_heard(CUES) == {"B": 0, "A": 9, "AA": 40, "C": 60}


def _named(title="Council Meeting", place_type="city"):
    m = Meeting("m1", "p1", "Sampleton", place_type, "GA", title, "City Council", turns_of(CUES))
    out, _ = name_place([m], {"m1": letters(CUES)}, {"m1": LIST}, Lists(firsts={"portia": 9, "milo": 9}))
    return {n.speaker_label: n for n in out["m1"]}


def test_a_meeting_from_end_to_end():
    named = _named()
    assert named["AA"].display == "Portia C." and named["AA"].official is None
    assert "C" not in named, "a student is never named"


def test_a_school_bodys_meeting_names_nobody():
    assert _named(title="School Board Meeting") == {}
