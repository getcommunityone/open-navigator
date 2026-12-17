"""Organizations and leaders a meeting mentions (#4321). Names here are made up, apart from public figures."""

import pytest
from llm.mentions.referenced import check, lines, prompt


def seg(text, start=0, speaker=1):
    return {"text": text, "start": start, "speaker": speaker}


def one(text, **row):
    line = lines.Line(7, 90, 1, text)
    row = {"n": 7, "sure": "high", "role": "mention", **row}
    return check.check([row], [line], ["Anna Torvald"], "Testville")


def test_segments_join_into_lines_of_one_voice():
    got = lines.to_lines([seg("We met with", 3), seg("Adler Homes LLC.", 5), seg("Thank you.", 8, 2)])
    assert [(x.number, x.start, x.text) for x in got] == [(1, 3, "We met with Adler Homes LLC."), (2, 8, "Thank you.")]


def test_picks_lines_with_names_and_drops_the_rest():
    talk = [seg("And so we will go on to the next part of the report for everyone here tonight.", k) for k in range(50)]
    said = [seg("The contract goes to Adler Construction for the new trail bridge this coming spring season.", 60),
            seg("Governor Newsom signed the new housing law and we have to follow it by the first of July.", 70),
            seg("Thank you, Mayor Torvald and members of the City Council, for your time here this evening.", 80)]  # fmt: skip
    got = [x.start for x in lines.pick(lines.to_lines([*talk, *said]))]
    assert got == [60, 70]


def test_a_name_said_often_is_sent_twice_at_most_and_the_cap_holds():
    said = [seg(f"Item {k}: Adler Construction asked for more time to finish the bridge work this season.", k) for k in range(40)]
    assert len(lines.pick(lines.to_lines(said))) == 2
    many = [seg(f"We then heard from Adler{chr(97 + k % 26)}{chr(97 + k // 26)} Construction about the bridge work.", k) for k in range(600)]
    assert sum(len(x.text) + 8 for x in lines.pick(lines.to_lines(many), max_chars=2000)) <= 2000


def test_keeps_an_organization_the_line_names():
    kept, refused = one("The PG and E crew will cut the power.", k="org", heard="PG and E", name="Pacific Gas and Electric",
                        type="company", role="partner")  # fmt: skip
    assert not refused
    assert (kept[0].kind, kept[0].norm, kept[0].start, kept[0].role) == ("organization", "pacific gas and electric", 90, "partner")


@pytest.mark.parametrize(
    ("text", "row", "why"),
    [
        ("We hired a firm.", {"k": "org", "heard": "Adler Homes", "name": "Adler Homes", "type": "company"}, "not in the line"),
        ("Senator Brandt is here.", {"k": "pol", "heard": "Senator Brandt", "name": "Lee Quixote", "title": "senator"},
         "name does not follow from the words"),
        ("Pastor Mark Adler will open.", {"k": "biz", "heard": "Mark Adler", "name": "Mark Adler", "title": "pastor and director",
         "org": "Elm Chapel"}, "clergy"),
        ("The city of Testville did it.", {"k": "org", "heard": "city of Testville", "name": "City of Testville", "type": "government"},
         "this place itself"),
        ("Senator Torvald is here.", {"k": "pol", "heard": "Senator Torvald", "name": "Anna Torvald", "title": "senator"},
         "this place's own official"),
        ("Mark Adler lives nearby.", {"k": "biz", "heard": "Mark Adler", "name": "Mark Adler", "title": "resident", "org": "Oak St"},
         "leads nothing we can name"),
        ("The City Council met.", {"k": "org", "heard": "City Council", "name": "City Council", "type": "government"}, "everyday words"),
    ],
)  # fmt: skip
def test_refuses_what_the_words_do_not_carry(text, row, why):
    kept, refused = one(text, **row)
    assert kept == [] and dict(refused) == {why: 1}


def test_a_name_the_words_do_not_support_stays_as_heard():
    kept, _ = one("Caltrans will close the ramp.", k="org", heard="Caltrans", name="State Roads Agency", type="government")
    assert kept[0].name == "Caltrans"


def test_short_answers_and_a_wrong_line_number():
    said = [lines.Line(7, 90, 1, "We will hear the next item."), lines.Line(8, 95, 1, "Adler Homes asks for a permit.")]
    kept, _ = check.check([{"k": "org", "n": 7, "name": "Adler Homes", "type": "company"}], said, [], "Testville")
    assert (kept[0].start, kept[0].heard, kept[0].role, kept[0].sure) == (95, "Adler Homes", "mention", "high")


def test_low_sure_and_unknown_role():
    row = {"k": "org", "heard": "Adler Homes", "name": "Adler Homes", "type": "company"}
    assert one("Adler Homes spoke.", **row, sure="low")[0] == []
    assert one("Adler Homes spoke.", **row, role="villain")[0][0].role == "mention"


def test_question_and_answer_round_trip():
    q = prompt.question("Testville", "MN", "Council", [lines.Line(3, 5, 1, "A"), lines.Line(9, 8, 1, "B")], ["Anna Torvald"])
    assert "3: A\n--\n9: B" in q and "Anna Torvald" in q
    assert prompt.parse_answer('Here: [{"k":"org"}]') == [{"k": "org"}]
    assert prompt.parse_answer("[]") == [] and prompt.parse_answer("none") is None
