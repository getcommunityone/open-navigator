"""#4892: names for Open Publica speaker numbers from introductions, chair calls and roll call (rules only)."""

from __future__ import annotations

from ingestion.openpublica.speaker_names import NAME_SOURCES, SpeakerName, name_speakers


def seg(i: int, start: float, speaker: int, text: str) -> dict:
    return {"id": i, "start": start, "end": start + 5, "speaker": speaker, "text": text}


def test_self_introduction_names_its_own_speaker():
    names = name_speakers(
        [
            seg(0, 0, 1, "We will now open public comment."),
            seg(
                1, 10, 2, "Good evening, my name is Jane Doe and I live on Elm Street."
            ),
        ],
        {},
    )
    assert names[2].name_source == "self_intro"
    assert names[2].name_tokens == ("jane", "doe")
    assert names[2].display == "Jane Doe"
    assert names[1].name_source == "none"


def test_chair_call_names_the_next_different_speaker():
    names = name_speakers(
        [
            seg(0, 0, 1, "Thank you. Our next speaker is Sam Lee."),
            seg(
                1,
                6,
                3,
                "Thank you for having me tonight. I want to talk about the road.",
            ),
        ],
        {},
    )
    assert names[3].name_source == "chair_call"
    assert names[3].name_tokens == ("sam", "lee")
    assert names[1].name_source == "none"


def test_chair_call_too_long_before_is_ignored():
    names = name_speakers(
        [
            seg(0, 0, 1, "Our next speaker is Sam Lee."),
            seg(1, 600, 3, "Thank you for having me tonight."),
        ],
        {},
    )
    assert names[3].name_source == "none"


def test_roll_call_names_the_answering_speaker_by_title_and_surname():
    names = name_speakers(
        [
            seg(0, 0, 1, "Please call the roll. Councilmember Smith?"),
            seg(1, 4, 4, "Here."),
        ],
        {},
    )
    assert names[4].name_source == "roll_call"
    assert names[4].name_tokens == ("smith",)
    assert names[4].display == "Councilmember Smith"


def test_roll_call_skips_a_title_that_is_not_a_surname():
    names = name_speakers(
        [seg(0, 0, 1, "Thank you Mr. Chairman"), seg(1, 3, 4, "Yes.")], {}
    )
    assert names[4].name_source == "none"


def test_two_different_names_on_one_number_is_a_conflict():
    # Open Publica often gives the podium microphone one number for every resident.
    names = name_speakers(
        [
            seg(0, 0, 2, "My name is Jane Doe and I live on Elm Street."),
            seg(1, 200, 1, "Thank you."),
            seg(2, 210, 2, "My name is Robert Lee and I live on Oak Road."),
        ],
        {},
    )
    assert names[2].name_source == "conflict"
    assert names[2].display is None


def test_agreeing_evidence_keeps_the_fullest_name():
    names = name_speakers(
        [
            seg(0, 0, 1, "Our next speaker is Jane."),
            seg(1, 5, 2, "Hi, my name is Jane Doe and I live on Elm Street."),
        ],
        {},
    )
    assert names[2].name_tokens == ("jane", "doe")
    assert names[2].name_source == "self_intro"


def test_roll_call_surname_agrees_with_a_full_name():
    names = name_speakers(
        [
            seg(0, 0, 1, "Commissioner Smith?"),
            seg(1, 3, 5, "Present."),
            seg(2, 300, 1, "Next item."),
            seg(3, 310, 5, "My name is Ann Smith and I live here in the district."),
        ],
        {},
    )
    assert names[5].name_tokens == ("ann", "smith")


def test_a_student_is_never_named():
    names = name_speakers(
        [
            seg(0, 0, 1, "Next speaker is Maya Ruiz."),
            seg(
                1,
                5,
                2,
                "Hi, I'm a junior at Central High School and I want to talk about buses.",
            ),
        ],
        {},
    )
    assert names[2].name_source == "suppressed"
    assert names[2].display is None


def test_openpublica_names_win():
    names = name_speakers(
        [seg(0, 0, 2, "My name is Jane Doe and I live on Elm Street.")],
        {"2": {"name": "Janet Doe", "attribution": {}}},
    )
    assert names[2].name_source == "openpublica"
    assert names[2].name_tokens == ("janet", "doe")


def test_every_source_is_a_known_value_and_no_segments_gives_nothing():
    assert name_speakers(None, {}) == {}
    assert SpeakerName(1, "none").display is None
    assert set(NAME_SOURCES) >= {
        "openpublica",
        "self_intro",
        "chair_call",
        "roll_call",
        "conflict",
        "suppressed",
        "none",
    }


def test_loose_i_am_form_needs_a_first_and_last_name():
    names = name_speakers([seg(0, 0, 2, "Hey, I'm official and here to help.")], {})
    assert names[2].name_source == "none"
    names = name_speakers([seg(0, 0, 2, "Hi, I'm Dana Price.")], {})
    assert names[2].name_tokens == ("dana", "price")


def test_motion_by_or_thank_you_is_not_a_roll_call():
    names = name_speakers(
        [seg(0, 0, 1, "We have a motion by Commissioner Jones."), seg(1, 4, 2, "Aye.")],
        {},
    )
    assert names[2].name_source == "none"
    names = name_speakers(
        [seg(0, 0, 1, "Thank you for coming, Mr. Smith."), seg(1, 4, 4, "Yes.")], {}
    )
    assert names[4].name_source == "none"


def test_long_turn_ending_in_a_name_is_not_a_roll_call_unless_it_says_roll():
    long_turn = "We spent a long time on the budget tonight and I want to recognize Commissioner Jones"
    names = name_speakers([seg(0, 0, 1, long_turn), seg(1, 4, 2, "Yes.")], {})
    assert names[2].name_source == "none"
    names = name_speakers(
        [
            seg(
                0,
                0,
                1,
                "Madam clerk, will you please call the roll for us tonight. Commissioner Jones?",
            ),
            seg(1, 4, 2, "Here."),
        ],
        {},
    )
    assert names[2].name_source == "roll_call"


def test_chair_call_skips_a_short_interjection_and_checks_the_called_person():
    names = name_speakers(
        [
            seg(0, 0, 1, "Our next speaker is Jane Doe."),
            seg(1, 3, 5, "Thank you madam chair."),
            seg(
                2,
                6,
                6,
                "Hi, I'm a senior at Lincoln High and I want to talk about the bus routes.",
            ),
        ],
        {},
    )
    assert names[5].name_source == "none"
    assert names[6].name_source == "suppressed"


def test_chair_call_window_counts_from_the_end_of_a_long_calling_turn():
    names = name_speakers(
        [
            seg(
                0,
                0,
                1,
                "Welcome everyone to tonight's public hearing on the new park plan.",
            ),
            seg(1, 80, 1, "Our next speaker is Sam Lee."),
            seg(2, 90, 9, "Okay."),
            seg(
                3,
                200,
                3,
                "Thank you for having me tonight. I want to talk about the road.",
            ),
        ],
        {},
    )
    assert names[3].name_source == "chair_call"
