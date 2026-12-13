"""Unit tests for llm.openpublica.turns (#3410): segment merge, labels, names, role rules, the role call."""

from __future__ import annotations

import itertools
from types import SimpleNamespace

from llm.gemini.audio_extract import parse_turns
from llm.openpublica import turns as op


def seg(i, start, speaker, text):
    return {"id": i, "start": start, "end": start + 1, "text": text, "speaker": speaker}


def test_merge_joins_consecutive_same_speaker_and_sorts():
    segs = [
        seg(3, 12.0, 2, "Thanks."),
        seg(1, 1.2, 1, "Good evening."),
        seg(2, 4.0, 1, "Welcome | all."),
        seg(4, 15, 1, "Next."),
    ]
    turns = op.merge_segments(segs)
    assert [(t.start, t.speaker, t.text) for t in turns] == [
        (1, 1, "Good evening. Welcome / all."),
        (12, 2, "Thanks."),
        (15, 1, "Next."),
    ]


def test_merge_drops_unlabelled_and_empty():
    assert (
        op.merge_segments([{"id": 1, "start": 0, "text": "x"}, seg(2, 1, 3, "  ")])
        == []
    )
    assert op.has_speakers([seg(1, 0, 0, "a")]) and not op.has_speakers([{"text": "a"}])


def test_labels_are_stable_and_lines_parse():
    m = op.build_meeting(
        "openpublica:1",
        [seg(1, 0, 5, "Hello."), seg(2, 3, 7, "Hi."), seg(3, 6, 5, "Bye.")],
        {"5": {"name": "Ann Lee"}},
        {"ann lee"},
        set(),
        use_model=False,
    )
    parsed = parse_turns("\n".join(m.lines()))
    assert [t.speaker for t in parsed] == ["op:S5", "op:S7", "op:S5"]
    assert parsed[0].role == "official" and parsed[0].name == "Ann Lee"
    assert parsed[1].role == "unknown" and parsed[1].name == "-"


def test_short_name_and_private_names_shortened():
    assert op.short_name("Portia Clark") == "Portia C."
    assert op.short_name("Dr. Jane Q. Smith Jr.") == "Jane S."
    assert op.short_name("Cher") == "Cher"
    m = op.build_meeting(
        "v",
        [seg(1, 0, 1, "My name is Wade Lowry and I live at 12 Oak Street.")],
        {"1": {"name": "Wade Lowry"}},
        set(),
        set(),
        use_model=False,
    )
    assert m.roles[1] == "public" and m.names[1] == "Wade L."


def test_official_rules_roster_and_flag():
    turns = op.merge_segments([seg(1, 0, 1, "Order."), seg(2, 5, 2, "Aye.")])
    roles, basis = op.apply_role_rules(
        turns, {1: "Dr. Ann Lee", 2: "Bo Kim"}, {"ann lee"}, {"bo kim"}
    )
    assert roles == {1: "official", 2: "official"}
    assert basis[1] == "contact_official" and basis[2] == "comment_speaker.is_official"


def test_resident_self_introduction_needs_a_residence():
    assert op.is_self_introduction_resident("My name is Sam Poe, I live on Elm Road.")
    assert not op.is_self_introduction_resident(
        "My name is Sam Poe and I work for the city."
    )


def test_chair_cue_marks_next_speaker_public_only_in_public_comment():
    turns = op.merge_segments(
        [
            seg(1, 0, 1, "We now open public comment. State your name please."),
            seg(2, 9, 2, "Thank you, I have a concern."),
            seg(3, 20, 1, "Thank you."),
            seg(4, 22, 2, "Ok."),
            seg(5, 30, 1, "Next."),
            seg(6, 32, 2, "Ok."),
        ]
    )
    roles, basis = op.apply_role_rules(turns, {}, set(), set())
    assert roles == {2: "public"} and basis[2] == "chair_cue"
    many = [seg(100 + i, 40 + 2 * i, 2 if i % 2 else 1, "Aye.") for i in range(30)]
    assert op.apply_role_rules(op.merge_segments(many), {}, set(), set())[0] == {}
    turns = op.merge_segments(
        [seg(1, 0, 1, "Next speaker is the clerk."), seg(2, 9, 2, "Yes.")]
    )
    assert op.apply_role_rules(turns, {}, set(), set())[0] == {}


def test_chair_cue_never_overrides_an_official():
    turns = op.merge_segments(
        [seg(1, 0, 1, "Public comment, the floor is yours."), seg(2, 4, 2, "Thanks.")]
    )
    roles, _ = op.apply_role_rules(turns, {2: "Ann Lee"}, {"ann lee"}, set())
    assert roles[2] == "official"


class FakeClient:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    @property
    def messages(self):
        return self

    def create(self, **kw):
        self.calls += 1
        self.kw = kw
        return SimpleNamespace(
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text=self.reply)],
            usage=SimpleNamespace(
                input_tokens=1000,
                output_tokens=50,
                cache_read_input_tokens=0,
                cache_creation_input_tokens=0,
            ),
        )


def test_haiku_labels_only_unknown_speakers_and_costs_are_counted():
    segs = [
        seg(1, 0, 1, "Order."),
        seg(2, 5, 2, "I am the city attorney."),
        seg(3, 9, 3, "Hello"),
    ]
    client = FakeClient('{"op:S2": "staff", "op:S3": "bogus", "op:S9": "public"}')
    m = op.build_meeting(
        "v", segs, {"1": {"name": "Ann Lee"}}, {"ann lee"}, set(), client=client
    )
    assert client.calls == 1 and client.kw["model"] == "claude-haiku-5-5"
    assert "op:S1" not in client.kw["messages"][0]["content"]
    assert m.roles == {1: "official", 2: "staff", 3: "unknown"}
    assert m.role_cost_usd > 0 and m.role_model_called


def test_no_model_call_when_rules_decide_everything_or_budget_is_short():
    client = FakeClient("{}")
    op.build_meeting(
        "v",
        [seg(1, 0, 1, "Order.")],
        {"1": {"name": "Ann Lee"}},
        {"ann lee"},
        set(),
        client=client,
    )
    assert client.calls == 0
    m = op.build_meeting(
        "v", [seg(1, 0, 4, "Hello")], {}, set(), set(), budget_usd=0.0, client=client
    )
    assert client.calls == 0 and m.roles == {4: "unknown"}


def test_write_turns_and_pending_cost(tmp_path):
    m = op.MeetingTurns(
        "openpublica:1",
        [op.RawTurn(3, 1, "Hi.")],
        {1: "public"},
        {1: "Al B."},
        role_cost_usd=0.002,
    )
    path = op.write_turns(m, tmp_path, "S")
    assert (
        path.name == "turns-openpublica-S.txt"
        and path.read_text() == "3 | op:S1 | public | Al B. | Hi.\n"
    )
    assert (tmp_path / "openpublica:1" / "roles-openpublica-S-pending.json").exists()


def test_roll_call_makes_officials():
    turns = op.merge_segments(
        [seg(1, 0, 1, "Roll call. Commissioner Rumsey?"), seg(2, 5, 3, "Here.")]
    )
    roles, basis = op.apply_role_rules(turns, {}, set(), set())
    assert roles == {3: "official"} and basis[3] == "roll_call"


def _long(sp, start, text="Fine."):
    return [
        seg(100 * sp + i, start + 10 * i, sp, "word " * 20 + text) for i in range(4)
    ]


def test_title_with_a_matching_name_marks_the_next_speaker():
    turns = op.merge_segments(
        [seg(1, 100, 1, "Thank you. Commissioner Rumsey, your motion?"), *_long(2, 110)]
        + [seg(300, 200, 1, "Councilwoman Smith?"), *_long(3, 210)]
    )
    roles, basis = op.apply_role_rules(
        turns, {2: "Stephen Rumsey"}, {"bo smith"}, set()
    )
    assert (
        roles[2] == "official" and basis[2] == "addressed_by_title"
    )  # attributed name
    assert roles[3] == "official" and basis[3] == "addressed_by_title"  # roster surname


def test_bare_title_or_unmatched_name_never_marks():
    turns = op.merge_segments(
        [seg(1, 100, 1, "Thank you, Commissioner."), *_long(2, 110)]
        + [seg(300, 200, 1, "Madam Chair?"), *_long(3, 210)]
        + [seg(301, 300, 1, "Commissioner Jones?"), *_long(4, 310)]
    )
    assert op.apply_role_rules(turns, {4: "Pat Lee"}, {"bo smith"}, set())[0] == {}


def test_short_speaker_marked_only_by_address_goes_to_haiku():
    turns = op.merge_segments(
        [seg(1, 100, 1, "Commissioner Rumsey?"), seg(2, 105, 2, "Yes, I agree.")]
    )
    roles, _ = op.apply_role_rules(turns, {2: "Stephen Rumsey"}, set(), set())
    assert roles == {}


def test_title_introduction_only_in_first_fifteen_minutes():
    early = op.merge_segments([seg(1, 60, 2, "I'm Councilman Jones, district two.")])
    late = op.merge_segments([seg(1, 5000, 2, "I'm Councilman Jones, district two.")])
    assert op.apply_role_rules(early, {}, set(), set())[0] == {2: "official"}
    assert op.apply_role_rules(late, {}, set(), set())[0] == {}


def test_roster_surname_and_staff_rules():
    turns = op.merge_segments(
        [
            seg(1, 0, 1, "Madam Clerk, the minutes?"),
            seg(2, 4, 2, "They are in your packet."),
            seg(3, 9, 3, "I'm Jim Woodson, the deputy city attorney."),
            seg(4, 12, 1, "Thanks."),
            seg(5, 15, 3, "Yes."),
        ]
    )
    roles, basis = op.apply_role_rules(
        turns, {1: "Ann Lee-Rumsey"}, {"bo rumsey"}, set()
    )
    assert roles[2] == "staff" and basis[2] == "addressed_as_staff"
    assert roles[3] == "staff" and basis[3] == "staff_introduction"
    roles, basis = op.apply_role_rules(
        turns, {9: "Stephen Rumsey"}, {"bo rumsey"}, set()
    )
    assert roles[9] == "official" and basis[9] == "contact_official_surname"


def test_long_stretch_by_one_speaker_is_split():
    segs = [seg(i, i * 10, 1, "word " * 40) for i in range(30)]
    turns = op.merge_segments(segs)
    assert len(turns) > 3
    assert all(len(t.text) <= op.MAX_TURN_CHARS for t in turns)
    assert all(
        b.start - a.start <= op.MAX_TURN_SECONDS + 10
        for a, b in itertools.pairwise(turns)
    )


def test_roll_block_marks_the_members_who_answer_the_chairs_prompt():
    turns = op.merge_segments(
        [
            seg(
                1,
                30,
                1,
                "Please ask the members to introduce themselves and state their occupation.",
            ),
            seg(2, 40, 2, "Stephen Rumsey, business owner."),
            seg(3, 45, 3, "Portia Clark, manager."),
            seg(
                4, 50, 1, "Thank you. Now the first item is a long one " + "word " * 30
            ),
            seg(5, 90, 4, "I have a concern."),
        ]
    )
    roles, basis = op.apply_role_rules(turns, {}, set(), set())
    assert roles == {2: "official", 3: "official"} and basis[2] == "roll_block"
