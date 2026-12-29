"""Organizations and leaders a meeting mentions (#4321). Names here are made up, apart from public figures."""

from types import SimpleNamespace

import pytest
from llm.mentions.referenced import check, lines, officials, prompt, run, sweep
from llm.mentions.referenced.check import Reference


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
    many = [
        seg(f"We then heard from Adler{chr(97 + k % 26)}{chr(97 + k // 26)} Construction about the bridge work.", k)
        for k in range(600)
    ]
    assert sum(len(x.text) + 8 for x in lines.pick(lines.to_lines(many), max_chars=2000)) <= 2000


def test_keeps_an_organization_the_line_names():
    kept, refused = one("The PG and E crew will cut the power.", k="org", heard="PG and E", name="Pacific Gas and Electric",
                        type="company", role="partner")  # fmt: skip
    assert not refused
    assert (kept[0].kind, kept[0].norm, kept[0].start, kept[0].role) == (
        "organization",
        "pacific gas and electric",
        90,
        "partner",
    )


@pytest.mark.parametrize(
    ("text", "row", "why"),
    [
        ("We hired a firm.", {"k": "org", "heard": "Adler Homes", "name": "Adler Homes", "type": "company"}, "not in the line"),
        ("Senator Brandt is here.", {"k": "pol", "heard": "Senator Brandt", "name": "Lee Quixote", "title": "senator"},
         "name does not follow from the words"),
        ("Pastor Mark Adler will open.", {"k": "biz", "heard": "Mark Adler", "name": "Mark Adler", "title": "pastor and director",
         "org": "Elm Chapel"}, "leads a place of worship"),
        ("I, Mark Adler, as mayor of the city of Testville, declare it.",
         {"k": "pol", "heard": "Mark Adler", "name": "Mark Adler", "title": "mayor", "org": "Testville"}, "this place's own official"),
        ("Testville Police Department will help.",
         {"k": "org", "heard": "Testville Police Department", "name": "Testville Police Department", "type": "government"}, "this place itself"),
        ("My name is Mark Adler.", {"k": "org", "heard": "Mark Adler", "name": "Mark Adler", "type": "company"}, "a person"),
        ("The owner is Adler Homes.", {"k": "biz", "heard": "Adler Homes", "name": "Adler Homes", "title": "owner", "org": "Adler Homes"},
         "not a person"),
        ("Mark Adler, deputy commissioner.", {"k": "biz", "heard": "Mark Adler", "name": "Mark Adler", "title": "deputy commissioner",
         "org": "Department of Buildings"}, "government staff"),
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
    assert len(one("Adler Homes spoke.", **row, sure="low")[0]) == 1  # said in full, so nothing was guessed
    assert one("Adler Home spoke.", **{**row, "heard": "Adler Home"}, sure="low")[0] == []
    assert one("Adler Homes spoke.", **row, role="villain")[0][0].role == "mention"


def test_question_and_answer_round_trip():
    q = prompt.question("Testville", "MN", "Council", [lines.Line(3, 5, 1, "A"), lines.Line(9, 8, 1, "B")], ["Anna Torvald"])
    assert "3: A\n--\n9: B" in q and "Anna Torvald" in q
    assert prompt.parse_answer('Here: [{"k":"org"}]') == [{"k": "org"}]
    assert prompt.parse_answer("[]") == [] and prompt.parse_answer("none") is None


def test_a_long_line_keeps_the_stretch_with_the_names():
    text = (
        "we went on to talk about this for a while and then some more " * 8
        + "with the California Highway Patrol and Adler Homes LLC."
    )
    short = lines.shorten(text)
    assert "California Highway Patrol and Adler Homes LLC." in short and len(short) < 480


def test_parts_keep_every_line_in_order():
    said = [lines.Line(k, k, 1, "Adler Construction will fix the bridge. " * 5) for k in range(100)]
    got = lines.parts(said, 5000)
    assert [x for p in got for x in p] == said and len(got) > 3


def test_a_side_needs_words_that_take_it():
    row = {"k": "org", "name": "Adler Homes", "type": "company", "role": "opponent"}
    assert one("Adler Homes is here tonight.", **row)[0][0].role == "mention"
    assert one("Adler Homes is against the fee.", **row)[0][0].role == "opponent"


def test_a_neighbouring_place_is_not_this_place():
    assert check.is_own("Testville City Council", "testville") and check.is_own("City of Testville", "testville")
    assert not check.is_own("Testville Chamber of Commerce", "testville") and not check.is_own("Elmtown", "testville")


def _list():
    ca = "ocd-jurisdiction/country:us/state:ca/government"
    us = "ocd-jurisdiction/country:us/government"
    rows = [
        ("Ola Marsutchi", "Marsutchi", ca, "Assemblymember", "lower", "ocd-division/country:us/state:ca/sldl:66"),
        ("Emil Jordahl", "Jordahl", ca, "Senator", "upper", "ocd-division/country:us/state:ca/sldu:3"),
        ("Kari Skiff", "Skiff", us, "Senator", "upper", "ocd-division/country:us/state:ca"),
        ("Nils Oldman", "Oldman", ca, None, None, None),
    ]
    keys = ("name", "family_name", "place", "title", "chamber", "division")
    return officials.from_rows([dict(zip(keys, r, strict=True)) for r in rows])["CA"]


def test_politicians_take_the_spelling_on_the_states_list():
    find = lambda name, title, org="California": officials.find(name, title, org, _list())
    assert find("Ola Marisucci", "assemblymember").name == "Ola Marsutchi"
    assert find("Senator Jordahl", "state senator").name == "Emil Jordahl"
    assert find("Kari Skiff", "senator", "United States").name == "Kari Skiff"
    assert find("Kari Skiff", "state senator") is None
    assert find("Nils Oldman", "former state senator").name == "Nils Oldman"
    assert find("Senator Oldman", "former state senator") is None and find("Per Nobody", "senator") is None


def test_a_legislator_not_on_the_list_is_refused():
    said = [lines.Line(1, 5, 1, "Senator Per Nobody and Assemblymember Ola Marisucci came.")]
    rows = [{"k": "pol", "n": 1, "name": "Per Nobody", "title": "state senator", "org": "California"},
            {"k": "pol", "n": 1, "heard": "Ola Marisucci", "name": "Ola Marisucci", "title": "assemblymember", "org": "California"}]  # fmt: skip
    kept, refused = check.check(rows, said, [], "Testville", _list())
    assert [k.name for k in kept] == ["Ola Marsutchi"] and refused == {"not on the state's list": 1}


@pytest.mark.parametrize("name", ["Dock Use Rules", "Adler's contract", "Walk for Warriors", "IAD", "Parks and Rec"])
def test_rules_contracts_events_and_bare_letters_are_not_organizations(name):
    assert one(f"We heard about {name} today.", k="org", name=name, type="nonprofit")[0] == []


def test_a_college_president_is_not_a_politician():
    kept, _ = one("Ola Berg, president of Elm College, spoke.", k="pol", name="Ola Berg", title="president", org="Elm College")
    assert kept[0].kind == "business_leader"


def test_a_mayor_must_fit_the_one_listed_and_a_candidate_is_left_out():
    def mayor(name):
        line = lines.Line(1, 5, 1, f"Elmtown Mayor {name} came by.")
        row = {"k": "pol", "n": 1, "name": name, "title": "mayor", "org": "City of Elmtown"}
        return check.check([row], [line], [], "Testville", [], {"elmtown": "R. Nils Parsson"})[0]

    assert mayor("Nils Parson") and not mayor("RX Terrace")
    row = {"k": "pol", "name": "Ola Berg", "title": "candidate for governor", "org": "Illinois"}
    assert one("Ola Berg is running.", **row)[1] == {"a candidate, not an office": 1}


def test_a_leader_of_nothing_named_is_refused():
    row = {"k": "biz", "name": "Ola Berg", "title": "developer", "org": "unknown"}
    assert one("Developers like Ola Berg came.", **row)[1] == {"leads nothing we can name": 1}


def test_a_list_name_must_sound_like_the_words():
    line = lines.Line(1, 5, 1, "We had money from Aguilar Curry and others.")
    row = {"k": "pol", "n": 1, "heard": "Aguilar Curry", "name": "Kari Skiff", "title": "senator", "org": "United States"}
    assert check.check([row], [line], [], "Testville", _list())[0] == []


@pytest.mark.parametrize(
    ("name", "title", "org"),
    [
        ("Community Cares director", "director", "Community Cares"),
        ("Ola Berg", "executive director", "organization"),
        ("Ola Berg", "owner", "14 Elm Road building"),
        ("Ola Berg", "chair", "Utility Advisory Board"),
        ("Ola Berg", "owner", "Wilden Engineering"),
    ],
)
def test_leaders_need_a_name_and_a_real_organization_nearby(name, title, org):
    assert (
        one(
            f"We met {name} of Community Cares at 14 Elm Road, Utility Advisory Board.", k="biz", name=name, title=title, org=org
        )[0]
        == []
    )


def test_a_surname_heard_alone_is_the_serving_member():
    people = _list() + [officials.Official("Alva Jordahl", "alva", "jordahl", "CA", "", False, "")]
    assert officials.find("Alva Jordahl", "state senator", "California", people, "Senator Jordahl").name == "Emil Jordahl"
    assert officials.find("Alva Jordahl", "former state senator", "California", people, "Alva Jordahl").name == "Alva Jordahl"


def test_a_spelled_name_is_not_a_job():
    row = {"k": "biz", "name": "Ola Cookberg", "title": "chief operating officer", "org": "Elm Services"}
    assert one("Ola Cookberg, C O O K B E R G with Elm Services.", **row)[0] == []
    assert one("Ola Cookberg, COO of Elm Services.", **row)[0]


@pytest.mark.parametrize(
    ("name", "title", "org", "why"),
    [
        ("Ola Berg", "chairman", "Islamic Center of Elm", "leads a place of worship"),
        ("Ola Berg", "treasurer", "First Elm Church", "leads a place of worship"),
        ("Ola Berg", "senior pastor", "Elm House", "leads a place of worship"),
        ("Ola and Nils Berg", "owner", "Elm Care", "two people"),
        ("Ola Berg", "director", "Testville Health", "government staff"),
        ("Ola Berg", "co-chair", "Commission on Elm Trees", "government staff"),
        ("Ola Berg", "executive director", "Elm Housing Authority", "government staff"),
        ("Ola Berg", "director", "Testville Public Library", "government staff"),
        ("Ola Berg", "president", "Elm Recreation and Park District", "government staff"),
    ],
)
def test_faith_is_never_tied_to_a_person_and_public_staff_are_not_business(name, title, org, why):
    assert one(f"{name}, {title} of {org}.", k="biz", name=name, title=title, org=org)[1] == {why: 1}


def test_a_group_the_answer_calls_a_place_of_worship_names_no_leader():
    line = lines.Line(1, 5, 1, "Ola Berg is the president of Elm Fellowship.")
    rows = [
        {"k": "org", "n": 1, "heard": "Elm Fellowship", "name": "Elm Fellowship", "type": "worship"},
        {"k": "biz", "n": 1, "heard": "Ola Berg", "name": "Ola Berg", "title": "president", "org": "Elm Fellowship"},
    ]
    kept, refused = check.check(rows, [line], [], "Testville")
    assert [x.kind for x in kept] == ["organization"] and refused == {"leads a place of worship": 1}


def _known():
    seen = [("Home Depot", "Home Depot", "company", "AL")] * 3 + [("Elm Transit", "Elm Transit", "government", "AL")] * 2
    seen += [("EVT", "Elm Transit Authority", "government", "AL")] * 3 + [("EVT", "Eastern Tree Alliance", "nonprofit", "OH")] * 3
    seen += [("Police Department", "Elm Police Department", "government", "AL")] * 3
    return sweep.Known((heard, name, kind, state, f"m{i}") for i, (heard, name, kind, state) in enumerate(seen))


def test_a_name_accepted_elsewhere_is_found_without_a_question():
    line = lines.Line(4, 60, 1, "They went to the Home Depot, then Elm Transit and the Police Department.")
    found = sweep.sweep([line], _known(), "AL", "Testville")
    assert [(x.name, x.type_code, x.start) for x in found] == [("Home Depot", "company", 60)]


def test_letters_mean_what_they_mean_in_that_state():
    line = lines.Line(4, 60, 1, "We met with EVT today.")
    assert [x.name for x in sweep.sweep([line], _known(), "AL", "Testville")] == ["Elm Transit Authority"]
    assert [x.name for x in sweep.sweep([line], _known(), "OH", "Testville")] == ["Eastern Tree Alliance"]
    assert sweep.sweep([line], _known(), "TX", "Testville") == []


def test_the_sweep_leaves_out_this_place_and_names_already_found():
    line = lines.Line(4, 60, 1, "The Home Depot opens. The Home Depot hires.")
    assert len(sweep.sweep([line], _known(), "AL", "Testville")) == 1
    assert sweep.sweep([line], _known(), "AL", "Testville", {"home depot"}) == []
    assert sweep.sweep([line], _known(), "AL", "Home Depot") == []


def _request(meeting: str, part: int, chars: int = 400) -> dict:
    return {"custom_id": f"{meeting}_{part}", "params": {"system": "", "messages": [{"content": "x" * chars}]}}


def test_a_meeting_is_bought_whole_or_not_at_all():
    rates = {"input_usd_per_1m": 1.0, "output_usd_per_1m": 1.0}
    groups = [[_request("a", 0), _request("a", 1)], [_request("b", 0), _request("b", 1)]]
    one = run.estimate_usd(groups[0][0], rates)
    picked, usd = run.fit(groups, 3.5 * one, rates)
    assert [r["custom_id"] for r in picked] == ["a_0", "a_1"]
    assert usd == pytest.approx(2 * one)


def test_a_request_id_gives_back_its_meeting_and_part():
    assert run.split_id("0b1-2c_13") == ("0b1-2c", 13)
    assert run.split_id("0b12c") == ("0b12c", 0)  # the first test asked about a meeting in one piece


def test_a_swept_reference_says_where_it_came_from():
    found = Reference(
        "organization", "home depot", "Home Depot", "Home Depot", "company", None, None, "mention", "At Home Depot.", 7, "known"
    )
    row = run.reference_row("openpublica:m1", found, "v3")
    assert row[0] == "openpublica:m1"
    assert row[-3:] == ("sweep", "high", "v3")


def test_an_answer_that_is_not_json_is_not_ok():
    def result(text: str, stop: str) -> SimpleNamespace:
        message = SimpleNamespace(
            usage=SimpleNamespace(input_tokens=5, output_tokens=2),
            content=[SimpleNamespace(type="text", text=text)],
            stop_reason=stop,
        )
        return SimpleNamespace(custom_id="m1_2", result=SimpleNamespace(type="succeeded", message=message))

    assert run.answer_row(result("[]", "end_turn"))["status"] == "ok"
    cut = run.answer_row(result('[{"k":"org"', "max_tokens"))
    assert (cut["meeting_id"], cut["part"], cut["status"], cut["answer"]) == ("m1", 2, "max_tokens", None)


def test_a_phrase_the_model_passes_over_is_not_swept():
    known = sweep.Known(("Elm Hall Trust", "Elm Hall Trust", "nonprofit", "AL", f"m{i}") for i in range(3))
    line = lines.Line(4, 60, 1, "We were at the Elm Hall Trust.")
    for i in range(10):
        known.shown([line], "AL", "Testville", ["elm hall trust"] if i < 3 else [], f"m{i}")
    assert sweep.sweep([line], known, "AL", "Testville")
    known.keep_listed()
    assert sweep.sweep([line], known, "AL", "Testville") == []


def test_a_phrase_the_model_lists_when_shown_is_kept():
    known = _known()
    line = lines.Line(4, 60, 1, "They went to the Home Depot.")
    for i in range(4):
        known.shown([line], "AL", "Testville", ["home depot"] if i < 3 else [], f"m{i}")
    known.keep_listed()
    assert [x.name for x in sweep.sweep([line], known, "AL", "Testville")] == ["Home Depot"]


@pytest.mark.parametrize(
    ("heard", "kind"), [("Heavenly Father", "worship"), ("Elm County", "government"), ("North Carolina", "government")]
)
def test_prayers_and_bare_places_are_never_swept(heard, kind):
    known = sweep.Known((heard, heard, kind, "AL", f"m{i}") for i in range(5))
    assert known.phrases == {}


def test_a_places_own_department_is_not_swept():
    known = sweep.Known(("Elmton Water and Power", "Elmton Water and Power", "government", "AL", f"m{i}") for i in range(3))
    line = lines.Line(4, 60, 1, "Call Elmton Water and Power.")
    assert sweep.sweep([line], known, "AL", "City of Elmton") == []
    assert len(sweep.sweep([line], known, "AL", "Testville")) == 1


@pytest.mark.parametrize(
    ("heard", "name"),
    [
        ("Pastor Scott", "Pastor Scott"),
        ("Reverend Ada Quill", "Ada Quill"),
        ("Bishop Tom Quill", "Tom Quill"),
        ("Councilmember Quill", "Councilmember Quill"),
        ("Heavenly Father", "Heavenly Father"),
        ("Lord Jesus", "Lord Jesus"),
        ("Senate Bill 707", "Senate Bill 707"),
        ("Shirley Drive", "Shirley Drive"),
        ("District One", "District One"),
        ("City Hall", "City Hall"),
    ],
)
def test_people_prayers_bills_and_streets_are_not_organizations(heard, name):
    assert one(f"We thank {heard} today.", k="org", heard=heard, name=name, type="community")[0] == []


@pytest.mark.parametrize("name", ["Bishop Fox", "Ottawa Main Street", "Sister Cities International", "Church of Jesus Christ"])
def test_organizations_that_look_like_them_are_kept(name):
    assert [x.name for x in one(f"We thank {name} today.", k="org", heard=name, name=name, type="community")[0]] == [name]
