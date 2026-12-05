"""#1791: item episodes from fixture transcripts. Pure Python; nothing is sent to Jev or the database."""

import re

from llm.typesafe import episodes as ep
from llm.typesafe.episodes import Decision, split_episodes


def segs(lines, step=5.0, start=0.0):
    return [
        {"text": t, "start": start + i * step, "duration": step}
        for i, t in enumerate(lines)
    ]


ITEM1 = [
    "Next item is the fluoride ordinance.",
    "Staff says the fluoride level in our water is set by the county.",
    "I move approval of the fluoride ordinance.",
    "Second.",
    "All in favor say aye. Aye. The motion carries.",
]
ITEM2 = [
    "Next we have the parking garage lease.",
    "The lease runs ten years and the garage sits downtown.",
    "Motion to approve. Second. All in favor aye. Motion carries.",
]
KW = re.compile("fluoride", re.IGNORECASE)


def test_two_items_with_separate_votes_give_two_episodes():
    tail = ["Next item is fluoride again.", "Fluoride talk. Motion fails."]
    out = split_episodes("v", segs(ITEM1 + ITEM2 + tail), keyword_pattern=KW)
    assert len(out) == 3
    assert [e.keyword_hit for e in out] == [True, False, True]
    assert out[0].has_vote and out[1].has_vote
    assert "parking garage" not in out[0].text
    assert out[1].episode_no == 2


def test_next_we_have_starts_new_episode():
    lines = [
        "Discussion of the variance at the corner lot.",
        "Staff is done.",
        "Next we have the variance for the same property.",
        "The setback is five feet.",
    ]
    out = split_episodes("v", segs(lines))
    assert len(out) == 2
    assert out[1].text.startswith("Next we have")


def test_item_number_is_hard_boundary_but_bare_number_is_not():
    lines = [
        "The council discussed roads.",
        "Crews fixed potholes.",
        "Funding came from the state.",
        "Now item 4B concerns the library.",
        "The library needs a roof.",
    ]
    out = split_episodes("v", segs(lines))
    assert len(out) == 2 and out[1].text.startswith("Now item 4B")
    flat = [
        "The council discussed roads.",
        "About 4 people came.",
        "Then 12 more people spoke.",
        "Number 3 was loud.",
    ]
    assert len(split_episodes("v", segs(flat))) == 1
    words = [
        "Roads.",
        "More roads.",
        "Even more roads.",
        "Number seven on the agenda is the library.",
    ]
    assert len(split_episodes("v", segs(words))) == 2


def test_same_item_number_repeated_does_not_split():
    lines = [
        "Item 4B is the library.",
        "The roof leaks.",
        "Motion on item 4B. Second.",
        "The motion carries.",
    ]
    assert len(split_episodes("v", segs(lines))) == 1


def _long(n, hearing):
    body = [("X" * 20 + f" chunk{i}.") for i in range(n)]
    head = (
        ["Public hearing is now open."] if hearing else ["Staff presents the report."]
    )
    return (
        head + body + ["Motion to approve. Second. All in favor aye. Motion carries."]
    )


def test_long_public_hearing_read_in_full_and_long_non_hearing_truncated():
    hearing = split_episodes("v", segs(_long(14, True)), chunk_chars=30)
    assert len(hearing) == 1 and hearing[0].is_public_hearing
    assert len(hearing[0].chunks) >= 15 and not hearing[0].truncated
    plain = split_episodes("v", segs(_long(14, False)), chunk_chars=30)
    assert len(plain) == 1 and not plain[0].is_public_hearing
    assert plain[0].truncated and len(plain[0].chunks) == 8
    assert "Motion to approve" in plain[0].chunks[-1]  # the vote chunk closes the read


def test_turns_separable_with_marks_or_cues_only():
    marked = split_episodes(
        "v", segs([">> Good evening. >> My name is Ann. I oppose it. >> Thank you."])
    )
    assert marked[0].turns_separable and len(marked[0].turns) == 3
    cue_lines = [
        "Next speaker please.",
        "I support it.",
        "Name and address for the record.",
        "I oppose it.",
    ]
    assert split_episodes("v", segs(cue_lines))[0].turns_separable
    none = split_episodes(
        "v", segs(["Staff describes the plan.", "The budget is large."])
    )
    assert not none[0].turns_separable and none[0].turns == ()
    one_cue = split_episodes("v", segs(["Next speaker please.", "I support it."]))
    assert not one_cue[0].turns_separable


def test_coverage_gate_low_coverage_gap_and_mid_sentence():
    lines = ["Staff describes the plan.", "The budget is large.", "Motion carries."]
    assert split_episodes("v", segs(lines), video_seconds=15.0)[0].coverage_ok
    low = split_episodes("v", segs(lines), video_seconds=1000.0)[0]
    assert not low.coverage_ok and "low_coverage" in low.reasons
    gappy = segs(lines)
    gappy[2]["start"] += 200
    g = split_episodes("v", gappy)[0]
    assert not g.coverage_ok and "caption_gap" in g.reasons
    # A connective start alone is not a failure: auto captions have no punctuation.
    soft = split_episodes(
        "v", segs(["and so the council then agreed", "The budget is large."])
    )[0]
    assert "mid_sentence" not in soft.reasons
    # Opening on the tail of someone else's vote is.
    tail = split_episodes("v", segs(["Motion carries.", "The budget is large."]))[0]
    assert not tail.coverage_ok and "mid_sentence" in tail.reasons


def test_privacy_drops_individual_case_chunks_only_when_sensitive():
    lines = [
        "The school safety policy covers all campuses.",
        "My daughter at Central Elementary was hurt last week.",
        "Case number 24-CV-1182 is pending.",
        "The board should adopt the policy.",
    ]
    off = split_episodes("v", segs(lines), chunk_chars=60)[0]
    assert off.dropped_chunks == 0
    on = split_episodes("v", segs(lines), chunk_chars=60, sensitive=True)[0]
    assert on.dropped_chunks >= 1 and "privacy_drop" in on.reasons
    joined = " ".join(on.chunks)
    assert "Central Elementary" not in joined and "24-CV-1182" not in joined


def test_decision_anchoring_by_overlap():
    lines = ITEM1 + ITEM2
    match = Decision(
        "d1",
        "Approve the fluoride ordinance for county water",
        "approved",
        {"yes": 5},
        "Fluoride ordinance approved",
    )
    other = Decision(
        "d2",
        "Rezone the airport hangar parcel to industrial use",
        None,
        None,
        "Airport rezoning",
    )
    out = split_episodes("v", segs(lines), decisions=[match, other])
    assert (
        out[0].decision_id == "d1" and out[0].item_name == "Fluoride ordinance approved"
    )
    assert out[1].decision_id is None and out[1].item_name is None


def test_plain_text_input_and_empty():
    out = split_episodes("v", "Next item is roads. Staff speaks. Motion carries.")
    assert out and out[0].start_s is None
    assert split_episodes("v", "") == []


def test_load_decisions_parses_rows():
    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params):
            assert params == ["v"]

        def fetchall(self):
            return [("7", "Approve it", "approved", '{"yes": 6}', "Headline")]

    class Conn:
        def cursor(self):
            return Cur()

        def rollback(self):
            pass

    assert ep.load_decisions(Conn(), "v") == [
        Decision("7", "Approve it", "approved", {"yes": 6}, "Headline")
    ]


def test_untimed_text_is_not_a_coverage_failure():
    # LocalView raw_text has no timings: coverage is unknown there, not failed.
    untimed = [
        {
            "text": "Staff describes the plan. The budget is large. Motion carries.",
            "start": 0.0,
        }
    ]
    e = split_episodes("v", untimed, video_seconds=7200.0)[0]
    assert "low_coverage" not in e.reasons
