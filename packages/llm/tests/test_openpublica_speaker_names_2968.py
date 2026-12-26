"""Names for numbered voices (#2968): one test per mistake found by hand-checking real meetings. Names here are made up."""

from types import SimpleNamespace

import pytest
from llm.openpublica.speaker_names import (
    checks,
    choose,
    clues,
    people,
    prompt,
    rules,
    run,
)


def turn(voice, text, start=0):
    return [start, voice, len(text.split()), text]


def rule(first, last, tier="A said it", role="public", kind="my_name", quote=""):
    return {"f": first, "l": last, "tier": tier, "role": role, "why": [(kind, 0, quote)]}


def pick(turns, rules=None, answers=(), minors=(), listed=(), firsts=("anna", "mark", "rachel", "diane")):
    words = {}
    for t in turns:
        words[t[1]] = words.get(t[1], 0) + t[2]
    words = {s: max(n, choose.MIN_WORDS) for s, n in words.items()}
    return choose.choose(turns, words, rules or {}, list(answers), set(minors), list(listed), set(firsts))


def ai(v, name, sure="high", **kw):
    return {"v": v, "name": name, "role": "public", "sure": sure, "minor": False, "proof": "", **kw}


def test_says_own_name_is_a_clue_but_her_name_is_not():
    own = clues.clues([turn(1, "Hello, my name is Anna Torvald and I live on Elm Street.")])
    other = clues.clues([turn(1, "We hired a grant writer. Her name is Anna Torvald. Thank you all.")])
    assert [c[3] for c in own] == ["my_name"]
    assert other == []


def test_model_name_refused_when_the_voice_talks_about_someone_else():
    turns = [turn(1, "Any reports?"), turn(2, "Yes, we hired a grant writer, her name is Anna Torvald, welcome her.")]
    named, refused = pick(turns, answers=[ai(2, "Anna Torvald")])
    assert named == {} and refused == {"no words point to this voice": 1}


def test_person_spoken_to_is_not_the_speaker():
    turns = [turn(1, "Any comments from the council tonight?"), turn(2, "Thank you, Mayor Torvald. I support this plan.")]
    assert checks.evidence(turns, 2, "Torvald") is None


def test_called_on_then_speaks():
    turns = [turn(1, "Our next speaker is Anna Torvald."), turn(2, "Good evening. I am here about the new park plan.")]
    named, _ = pick(turns, answers=[ai(2, "Anna Torvald")])
    assert (named[2].first, named[2].last, named[2].basis) == ("Anna", "Torvald", "called on")


def test_clerk_reading_the_roll_is_not_named_from_it():
    turns = [
        turn(1, "Commissioner Adler."), turn(2, "Here."), turn(1, "Commissioner Brandt."), turn(3, "Here."),
        turn(1, "Commissioner Castell."), turn(4, "Here."), turn(1, "Thank you."),
    ]  # fmt: skip
    assert checks.reads_the_roll(turns, 1, "Castell")
    assert not checks.reads_the_roll(turns, 4, "Castell")


def test_one_voice_answering_for_two_people_is_not_named():
    turns = [
        turn(1, "Councilmember Adler."), turn(2, "Present."), turn(1, "Councilmember Brandt."), turn(2, "Present."),
        turn(1, "Mayor Castell."), turn(3, "Present."),
    ]  # fmt: skip
    assert checks.only_shared_roll_answers(turns, 2, "Brandt", people.same)
    assert not checks.only_shared_roll_answers(turns, 3, "Castell", people.same)
    real = [*turns, turn(1, "Councilmember Brandt."), turn(2, "I would like to ask staff how much the new trucks cost us.")]
    assert not checks.only_shared_roll_answers(real, 2, "Brandt", people.same)


@pytest.mark.parametrize(
    ("spoken", "first", "listed", "kept"),
    [
        ("Pratin Adler.", "Pratin", [], None),  # a misheard "Pro Tem Adler"
        ("Councilmember Adler.", "Rachel", [], None),  # borrowed from someone with a similar surname
        ("Councilmember Adler.", "Rachel", [("Rachel", "Adler")], "Rachel"),
        ("And now Councilmember Diane Adler.", "Diane", [], "Diane"),
    ],
)
def test_first_name_needs_support(spoken, first, listed, kept):
    turns = [turn(1, "Next we will hear from the council. " + spoken), turn(2, "Thank you, I have a few things to report.")]
    named, _ = pick(turns, rules={2: rule(first, "Adler", role="official", kind="called")}, listed=listed)
    assert (named[2].first, named[2].last) == (kept, "Adler")


@pytest.mark.parametrize("how", ["flag", "rule", "answer"])
def test_a_minor_is_never_named(how):
    turns = [turn(1, "Good evening. My name is Anna Torvald. I'm a senior at the high school and I love the library.")]
    named, refused = pick(
        turns,
        rules={1: rule("Anna", "Torvald", role="minor (no name)" if how == "rule" else "public")},
        answers=[ai(1, "Anna Torvald", minor=how == "answer")],
        minors={1} if how == "flag" else (),
    )
    assert named == {} and refused == {"minor": 1}


def test_low_sure_answers_and_weak_rules_are_left_out():
    turns = [turn(1, "Next is Anna Torvald."), turn(2, "Good evening, I am here about the new park plan.")]
    assert pick(turns, answers=[ai(2, "Anna Torvald", sure="low")])[0] == {}
    assert pick(turns, rules={2: rule("Anna", "Torvald", tier="D weak")})[0] == {}


def test_first_name_only_is_kept_as_a_first_name():
    named, _ = pick([turn(1, "Hi, my name's Anna, I want to talk about the parks.")], answers=[ai(1, "Anna")])
    assert (named[1].first, named[1].last) == ("Anna", None)


def test_prompt_sends_the_lines_around_unnamed_voices_and_stays_short():
    turns = [turn(9, f"Filler sentence number {i} about nothing at all.") for i in range(2000)]
    turns[1000:1000] = [turn(1, "Next is Anna Torvald."), turn(2, "Good evening, I am here about the park.")]
    text = prompt.build_prompt(
        turns, [2], place="Testville", state_code="MN", body="Council", known=["Mark Adler (mayor)"], summary_names=[]
    )
    assert "V1: Next is Anna Torvald.\nV2: Good evening" in text and text.endswith("Name these voices: V2")
    assert len(text) < prompt.MAX_PROMPT_CHARS + 2000


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ('Here:\n[{"v":"V3","name":"Anna"}]', [{"v": 3, "name": "Anna"}]),
        ("[]", []),
        ('[{"v":3,"name":"An', None),
        ("I can't tell.", None),
    ],
)
def test_parse_answer(text, want):
    assert prompt.parse_answer(text) == want


def meeting(mid="a" * 24, title="City Council Regular Meeting", turns=None):
    talk = [turn(1, "Please go on with the next part of the report for us now.") for _ in range(rules.MIN_TURNS)]
    intro = [
        turn(1, "Our next speaker is Mister Torvald. Please come up to the podium."),
        turn(2, "Good evening council, I came to ask about the sidewalks on my block. " * 3),
        turn(3, "Hello, my name is Anna Adler and I live on Elm Street. " + "Please fix the sidewalks on my block. " * 5),
    ]
    return rules.Meeting(mid, "testville", "Testville", "city", "MN", title, "Council", turns or intro + talk)


def test_rules_name_the_sure_voice_and_ask_about_the_rest():
    v = rules.read_place([meeting()], rules.Lists())[0]
    assert (v.rules[3]["f"], v.rules[3]["l"], v.rules[3]["tier"]) == ("Anna", "Adler", "A said it")
    assert 3 not in v.ask and {1, 2} <= set(v.ask)


def test_school_meetings_are_never_asked_about():
    v = rules.read_place([meeting(title="Testville School Board Meeting")], rules.Lists())[0]
    assert v.ask == [] and v.meeting.is_school


def test_lists_split_names_and_match_the_place():
    lists = rules.build_lists(
        [("Dr. Anna B. Torvald, Jr.", "Council Member", "City of Testville", "MN")], [("m1", "Mark Adler (Chair)")], []
    )
    m = meeting("m1")
    assert lists.for_place(m) == [(["Anna", "B", "Torvald"], "council member")]
    assert set(lists.pairs(m)) == {("Anna", "Torvald"), ("Mark", "Adler")}


def test_segments_become_turns_whatever_the_speaker_format():
    seg = [
        {"id": 0, "start": 0, "end": 2, "text": "Good evening.", "speaker": "SPEAKER_05"},
        {"id": 1, "start": 2, "end": 4, "text": "Welcome all.", "speaker": 5},
        {"id": 2, "start": 4, "end": 6, "text": "word " * 200, "speaker": 6},
        {"id": 3, "start": 6, "end": 7, "text": "lost", "speaker": None},
    ]
    turns = run.compact_turns(seg)
    assert turns[0] == [0, 5, 4, "Good evening. Welcome all."]
    assert turns[1][:3] == [4, 6, 200] and len(turns[1]) == 5


def test_requests_stop_at_the_cap():
    v = rules.read_place([meeting()], rules.Lists())[0]
    one = run.request_for(v)
    rates = {"input_usd_per_1m": 0.05, "output_usd_per_1m": 0.25}
    each = run.estimate_usd(one, rates)
    picked, usd = run.fit([one] * 10, each * 3.5, rates)
    assert len(picked) == 3 and usd == pytest.approx(each * 3)
    assert one["params"]["output_config"] == {"effort": "low"} and one["params"]["system"] == prompt.SYSTEM


def test_download_starts_again_after_a_dropped_connection():
    calls = []

    class Batches:
        def results(self, batch_id):
            calls.append(batch_id)
            yield "first"
            if len(calls) < 3:
                raise ConnectionError("dropped")
            yield "second"

    client = SimpleNamespace(messages=SimpleNamespace(batches=Batches()))
    assert run.download(client, "b1", wait=lambda s: None) == ["first", "second"]
    assert calls == ["b1"] * 3


def test_a_cut_off_answer_is_stored_as_cut_off():
    def result(text, stop):
        msg = SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            stop_reason=stop,
            usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        )
        return SimpleNamespace(custom_id="m1", result=SimpleNamespace(type="succeeded", message=msg))

    assert run.answer_row(result('[{"v":1,"name":"An', "max_tokens"))["status"] == "max_tokens"
    ok = run.answer_row(result('[{"v":"V1","name":"Anna"}]', "end_turn"))
    assert (ok["status"], ok["answer"], ok["output_tokens"]) == ("ok", [{"v": 1, "name": "Anna"}], 20)


def council_of(name, n=3):
    """Meetings where the chair calls on Councilmember ``name``, whose first name nobody says."""
    talk = [turn(1, f"Thank you. Next I'll go to Councilmember {name}."),
            turn(2, "Thank you. I support this plan and I want to thank the staff for their work on it. " * 3)]  # fmt: skip
    return [meeting(mid=str(k) * 24, turns=talk * 10) for k in range(n)]


@pytest.mark.parametrize(("member", "said"), [("Reed", "Reedis"), ("Johnson", "Janssen"), ("Wheeler", "Willer")])
def test_a_resident_keeps_the_surname_they_say(member, said):
    visit = meeting(mid="b" * 24, turns=[
        turn(1, f"Councilmember {member}."), turn(2, "I have one question for staff about the cost of this plan tonight."),
        turn(5, f"Good evening. My name is Desiree {said}. " + "Please fix the sidewalks on my block. " * 6),
    ])  # fmt: skip
    found = next(v for v in rules.read_place([*council_of(member), visit], rules.Lists()) if v.meeting.meeting_id[0] == "b")
    assert (found.rules[5]["f"], found.rules[5]["l"], found.rules[5]["role"]) == ("Desiree", said, "public")


def test_an_official_gets_the_listed_spelling_when_the_first_name_agrees():
    lists = rules.build_lists([("Malcolm Jollie", "Council Member", "Testville", "MN")], [], [])
    m = meeting(turns=[turn(4, "I'm Malcolm Jolly, council member for the third ward, and I have a short report. " * 3)] * 2)
    found = rules.read_place([m], lists)[0].rules[4]
    assert (found["f"], found["l"].lower()) == ("Malcolm", "jollie")


def test_several_votes_heard_as_one_voice_name_nobody():
    turns = [turn(1, "Moved and second. Voting, Mr. Adler."), turn(3, "Yes. Yes. Yes. Yes.")]
    assert checks.evidence(turns, 3, "Adler") is None
    assert checks.evidence([turns[0], turn(3, "Yes.")], 3, "Adler") == "called on"


@pytest.mark.parametrize(
    ("said", "want"),
    [
        ("My name is Major General Anna Torvald and I serve here.", ["Anna", "Torvald"]),
        ("Hello, my name is Nils Ranström and I live on Elm.", ["Nils", "Ranström"]),
        ("My name is José Muñoz-Peña, resident.", ["José", "Muñoz-Peña"]),
    ],
)
def test_ranks_are_dropped_and_accents_kept(said, want):
    assert clues.clues([turn(1, said)])[0][1] == want


def test_a_bare_rank_is_not_a_name():
    assert not [c for c in clues.clues([turn(1, "I am Major General and proud of it.")]) if c[3] == "i_am"]


def test_an_accented_name_is_found_in_the_words():
    assert checks.evidence([turn(1, "My name is Nils Ranström.")], 1, "Nils Ranström") == "says own name"


def test_a_child_introduced_by_a_parent_is_a_minor():
    said = [turn(1, "I live on Elm Street and this is my daughter Sarah."), turn(2, "Hi, I am Sarah Adler."), turn(1, "Thank you.")]
    does = clues.func(said)
    assert does[2]["kid"] == 1 and does[1]["kid"] == 0


@pytest.mark.parametrize(
    ("said", "young"),
    [
        ("Hello, my name is Anna Torvald. I am the co-president of Dream Club, and I'm currently a senior at Elm High School.", True),
        ("My name is Anna Torvald. I'm uh senior at MSU studying biology.", True),
        ("My name is Anna Torvald and I'm a 10th grade student.", True),
        ("My name is Anna Torvald, student representative.", True),
        ("My name is Anna Torvald, I'm 16 and I go to Elm Middle School.", True),
        ("My name is Anna Torvald, and I serve as the co-vice chair of Mayor's Youth Council representing District I.", True),
        ("I'm Anna Torvald, and I am the vice president of the Mayor's Youth Commission.", True),
        ("My name is Anna Torvald. I'm also a senior, and I joined LEAP for the hours.", True),
        ("My name is Anna Torvald. I'm a resident and student.", True),
        ("I'm Anna Torvald and I'm working on my Girl Scout Gold Award.", True),
        ("My name is Anna Torvald. I'm a senior citizen on a fixed income.", False),
        ("I'm Councilmember Anna Torvald. I want to thank the youth council for coming tonight.", False),
        ("My name is Anna Torvald and I'm a senior planner with the city.", False),
        ("My name is Anna Torvald, I'm a fifth grade teacher.", False),
        ("My name is Anna Torvald and I'm a junior partner at Adler Law.", False),
        ("My name is Anna Torvald and I'm a 12 year resident of Elm Street.", False),
        ("My name is Anna Torvald. I'm the director of student services.", False),
    ],
)
def test_students_are_found_and_staff_are_not(said, young):
    assert bool(clues.func([turn(1, said)])[1]["kid"]) is young


def test_your_name_is_belongs_to_someone_else():
    assert not clues.clues([turn(1, "When you walked up, you said your name is Mark Adler.")])


def test_a_council_member_is_not_a_resident_with_the_same_surname():
    town = people.Town()
    for k in range(3):
        town.add(["Mark", "Reed"], "council member", str(k), 3, "roster")
    town.build()
    summary = [["Anna", "Reed"]]
    said = [(1, ["Reed"], "councilman", "called", 1.5, 5, "Councilman Reed. >> Thank you", "")]
    got = people.resolve(said, {1: 99}, town, summary, {}, {})[1]
    assert (got["f"].lower(), got["l"].lower()) == ("mark", "reed")
    said = [(1, ["Reed"], "mr", "called", 1.5, 5, "Mr. Reed. >> Thank you", "")]
    assert people.resolve(said, {1: 99}, town, summary, {}, {})[1]["f"] is None


def test_a_club_member_beside_a_student_is_not_named():
    said = [turn(1, "My name is Anna Torvald. I am part of the health pathway club."), turn(2, "My name is Mark Adler. I'm 16 years old.")]
    assert clues.func(said)[1]["kid"] == 1
    said[0] = turn(1, "My name is Anna Torvald and I live at 12 Elm Street.")
    assert clues.func(said)[1]["kid"] == 0


def test_nobody_is_named_in_a_youth_commission_meeting():
    assert clues.youth_meeting("Youth Advisory Commission Meeting - May 5") and clues.youth_meeting("Student Council")
    assert not clues.youth_meeting("City Council Meeting") and not clues.youth_meeting(None, "Planning Commission")
    m = meeting(title="Youth Commission Meeting", turns=[turn(4, "My name is Anna Torvald and I have a report for you today. " * 4)] * 2)
    assert rules.read_place([m], rules.Lists())[0].minors == {4}


def test_a_student_member_called_on_is_not_named():
    said = [turn(1, "Now we hear from our student trustee, Anna Torvald."), turn(2, "Thank you. Our school had a busy week.")]
    assert clues.func(said)[2]["kid"] == 1


@pytest.mark.parametrize(
    "said",
    [
        "My name is Anna Torvald. I'm going to be a junior at Elm High School this fall.",
        "My name is Anna Torvald. I am the future president of the Key Club.",
        "My name is Anna Torvald and I'm going into my junior year.",
        "Hi, my name is Anna Torvald. I'm an 11-year-old girl who likes the park.",
        "I'm Anna Torvald. I was a senior this season and we wanted to thank you.",
        "My name is Anna Torvald. I am an Elm State senior, history major.",
        "I'm Anna Torvald. One thing the youth advisory committee does is help with the derby.",
    ],
)
def test_a_member_of_the_public_who_may_be_a_student_is_not_named(said):
    words = said + " Thank you for hearing us on this tonight."
    named, refused = pick([turn(1, words)], {1: rule("Anna", "Torvald")})
    assert named == {} and refused == {"may be a student": 1}
    assert pick([turn(1, words)], {1: rule("Anna", "Torvald", role="staff")})[0]


def test_a_first_name_alone_is_not_the_official_who_shares_it():
    turns = [
        turn(1, "Next speaker, please."),
        turn(2, "My name is Hilda with Neighbors Now. The public deserves more than promises of reform."),
    ]
    solberg = {2: rule("Hilda", "Solberg", tier="B one clue, known name", role="official")}
    out, refused = pick(turns, solberg, listed=[("Hilda", "Solberg")])
    assert out == {} and refused == {"surname never said": 1}
    said = [turn(1, "Supervisor Solberg."), turns[1]]
    assert pick(said, solberg, listed=[("Hilda", "Solberg")])[0][2].last == "Solberg"


def test_a_name_another_voice_gives_as_its_own_is_not_this_voice():
    turns = [
        turn(1, "Next up is Mark Torvald."),
        turn(2, "Thank you for the opportunity to speak here. I want to talk about the project on Elm Street."),
        turn(1, "Thanks, Larry. Following Larry is Mark."),
        turn(3, "Good evening. My name is Mark Torvald. I am a resident of Elm Street."),
    ]
    out, refused = pick(turns, answers=[ai(2, "Mark Torvald"), ai(3, "Mark Torvald")])
    assert set(out) == {3} and refused == {"another voice says this is their name": 1}


def test_a_saint_in_a_surname_is_kept():
    out, _ = pick(
        [turn(2, "Good afternoon. My name is Rachel St. Fleurine. I am the emergency manager.")],
        {2: rule("Rachel", "Fleurine")},
    )
    assert (out[2].first, out[2].last) == ("Rachel", "St. Fleurine")


def test_a_street_is_not_a_surname():
    turns = [turn(2, "Anna Kelly Path 84060. Actually, I wasn't planning to speak tonight.")]
    out, refused = pick(turns, {2: rule("Anna", "Path", kind="greet")})
    assert out == {} and refused == {"a street, not a surname": 1}
    assert pick([turn(2, "My name is Anna Lane and I live here.")], {2: rule("Anna", "Lane")})[0][2].last == "Lane"
