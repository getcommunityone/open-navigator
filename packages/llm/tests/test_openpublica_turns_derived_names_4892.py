"""#4892: llm.openpublica.turns fills speaker numbers OpenPublica left unnamed from the names heard in the meeting."""

from __future__ import annotations

from llm.openpublica import turns as op


def seg(i, start, speaker, text):
    return {"id": i, "start": start, "end": start + 5, "speaker": speaker, "text": text}


SEGS = [
    seg(0, 0, 1, "Please call the roll. Councilmember Smith?"),
    seg(1, 4, 4, "Here."),
    seg(2, 2000, 1, "We now open public comment. Our next speaker is Jane Doe."),
    seg(
        3,
        2006,
        2,
        "Good evening, my name is Jane Doe and I live on Elm Street, 120 Elm Street.",
    ),
]


def build(derived, school_board=False, speaker_names=None):
    return op.build_meeting(
        "openpublica:m1",
        SEGS,
        speaker_names or {},
        set(),
        set(),
        use_model=False,
        derived_names=derived,
        school_board=school_board,
    )


def test_derived_names_fill_unnamed_numbers_officials_full_residents_short():
    m = build({4: ("Councilmember Smith", "roll_call"), 2: ("Jane Doe", "self_intro")})
    assert m.roles[4] == "official"
    assert m.names[4] == "Councilmember Smith"
    assert m.names[2] == "Jane D."


def test_derived_resident_names_dropped_at_a_school_board_meeting():
    m = build(
        {4: ("Councilmember Smith", "roll_call"), 2: ("Jane Doe", "self_intro")},
        school_board=True,
    )
    assert m.names[4] == "Councilmember Smith"
    assert 2 not in m.names


def test_openpublica_name_wins_over_a_derived_one():
    m = build(
        {2: ("Jane Doe", "self_intro")}, speaker_names={"2": {"name": "Janet Doe"}}
    )
    assert m.names[2] == "Janet D."


def test_derived_display():
    assert op.derived_display(["jane", "doe"], None, "self_intro") == "Jane Doe"
    assert (
        op.derived_display(["smith"], "councilmember", "roll_call")
        == "Councilmember Smith"
    )
    assert op.derived_display(["smith"], "mr", "roll_call") == "Mr. Smith"
