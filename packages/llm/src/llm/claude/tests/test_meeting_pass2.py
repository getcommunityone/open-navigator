"""Offline tests for the Pass 2 code checks (#3042): quotes, outcomes from votes, the required summary."""

import json

from llm.claude import meeting_pass2 as p2
from llm.gemini.audio_extract import Turn

TURNS = p2.number_turns(
    [
        Turn(
            120,
            "s1:S2",
            "public",
            "Etter",
            "I am against this data center because of the noise and the water use.",
        ),
        Turn(5, "s1:S1", "official", "Mayor Marks", "We'll call the meeting to order."),
        Turn(
            300,
            "s1:S1",
            "official",
            "Mayor Marks",
            "All in favor of Resolution 2026-14? Motion carries five to one.",
        ),
    ]
)
SLUGS = {"data-centers.p1-allow"}


def answer(**over):
    base = {
        "summary": {
            "title": "Council approves data center resolution",
            "text": "The council passed Resolution 2026-14. A resident raised noise and water use.",
            "stated_outcomes": [{"item_id": "I1", "outcome": "passed"}],
        },
        "meeting": {"body_heard": "City Council", "is_public_meeting": True},
        "items": [
            {
                "item_id": "I1",
                "turn_id": "T3",
                "title": "Resolution 2026-14",
                "citation": "2026-14",
            }
        ],
        "votes": [
            {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"}
        ],
        "sides": [
            {
                "proposition_slug": "data-centers.p1-allow",
                "speaker_label": "s1:S2",
                "side": "against",
                "turn_id": "T2",
                "quote": "I am against this data center because of the noise",
            }
        ],
    }
    base.update(over)
    return json.dumps(base)


def test_turns_are_numbered_in_time_order():
    assert [(t.turn_id, t.t0_sec) for t in TURNS] == [
        ("T1", 5),
        ("T2", 120),
        ("T3", 300),
    ]
    assert p2.render_transcript(TURNS).splitlines()[1] == (
        "T2 [2:00] s1:S2 (public; Etter): I am against this data center because of the noise and the water use."
    )


def test_a_good_answer_passes():
    check = p2.check_answer(answer(), TURNS, SLUGS)
    assert check.parsed and check.needs_escalation() == []
    assert check.outcomes == {"I1": "passed"}
    assert len(check.sides_kept) == 1 and check.sides_kept[0]["role"] == "public"


def test_quote_checks_drop_bad_sides():
    bad = [
        {
            "proposition_slug": "data-centers.p1-allow",
            "speaker_label": "s1:S2",
            "side": "for",
            "turn_id": "T2",
            "quote": "I strongly support the data center",
        },  # not in the turn
        {
            "proposition_slug": "data-centers.p1-allow",
            "speaker_label": "s1:S1",
            "side": "against",
            "turn_id": "T2",
            "quote": "against this data center because of",
        },  # wrong speaker
        {
            "proposition_slug": "data-centers.p1-allow",
            "speaker_label": "s1:S2",
            "side": "neutral",
            "turn_id": "T2",
            "quote": "noise and the water use",
        },  # no neutral side
    ]
    check = p2.check_answer(answer(sides=bad), TURNS, SLUGS)
    reasons = [d["reason"] for d in check.sides_dropped]
    assert reasons[0] == "quote not found in that turn"
    assert reasons[1] == "speaker is not the speaker of that turn"
    assert reasons[2].startswith("side 'neutral'")
    assert check.sides_kept == []
    assert any("quote check" in r for r in check.needs_escalation())


def test_quote_match_ignores_case_and_punctuation():
    side = {
        "proposition_slug": "data-centers.p1-allow",
        "speaker_label": "s1:S2",
        "side": "against",
        "turn_id": "T2",
        "quote": "“I AM against this data-center, because”",
    }
    kept, dropped = p2.check_sides({"sides": [side]}, TURNS, SLUGS)
    assert len(kept) == 1 and dropped == []


def test_stated_result_wins_and_count_fills_unclear():
    # a carried motion to table is tabled, not passed
    assert p2.derive_outcome({"ayes": 5, "nays": 0, "result": "tabled"}) == (
        "tabled",
        None,
    )
    assert p2.derive_outcome({"ayes": 4, "nays": 1, "result": "withdrawn"}) == (
        "withdrawn",
        None,
    )
    # a two-thirds rezoning that fails 4-3: the chair's declaration stands, with a note
    outcome, note = p2.derive_outcome({"ayes": 4, "nays": 3, "result": "failed"})
    assert outcome == "failed" and "differs from the count" in note
    # the count decides only when the result is unclear
    assert p2.derive_outcome({"ayes": 2, "nays": 4, "result": "unclear"}) == (
        "failed",
        None,
    )
    assert p2.derive_outcome({"ayes": None, "nays": None, "result": "tabled"}) == (
        "tabled",
        None,
    )
    assert p2.derive_outcome({"result": "approved"}) == ("passed", None)
    assert p2.derive_outcome({"result": "something else"}) == ("unclear", None)


def test_outcome_synonyms_are_not_contradictions():
    summary = {
        "title": "Council approves resolution",
        "text": "Approved.",
        "stated_outcomes": [{"item_id": "I1", "outcome": "Approved"}],
    }
    assert (
        p2.check_answer(answer(summary=summary), TURNS, SLUGS).needs_escalation() == []
    )
    odd = {
        "title": "t",
        "text": "x",
        "stated_outcomes": [{"item_id": "I1", "outcome": "sent back"}],
    }
    problems = p2.check_answer(answer(summary=odd), TURNS, SLUGS).needs_escalation()
    assert len(problems) == 1 and "not one of" in problems[0]


def test_quote_must_be_whole_words():
    turn = p2.NumberedTurn(
        "T9",
        1,
        "s1:S3",
        "public",
        "-",
        "This proposal is unacceptable to the residents of our town.",
    )
    assert not p2.quote_in_turn("acceptable to the residents of", turn.text)
    assert p2.quote_in_turn("unacceptable to the residents of", turn.text)


def test_quote_marks_are_not_part_of_words():
    text = "He told us 'no more data centers in this county' last week, and residents' homes shook."
    assert p2.quote_in_turn("no more data centers in this county last week", text)
    assert p2.quote_in_turn("\u2018no more data centers in this county\u2019", text)
    assert p2.quote_in_turn("and residents homes shook", text)
    assert p2.normalize("Don't stop") == "don't stop"


def test_unquoted_or_invalid_sides_do_not_count_as_quote_failures():
    sides = [
        {
            "proposition_slug": "data-centers.p1-allow",
            "speaker_label": "s1:S2",
            "side": "against",
            "turn_id": "T2",
            "quote": "I am against this data center because of the noise",
        },
        {
            "proposition_slug": "data-centers.p1-allow",
            "speaker_label": "s1:S1",
            "side": "maybe",
            "turn_id": "T1",
        },
        {
            "proposition_slug": "nope",
            "speaker_label": "s1:S1",
            "side": "no_side",
            "turn_id": "T1",
        },
    ]
    check = p2.check_answer(answer(sides=sides), TURNS, SLUGS)
    assert len(check.sides_dropped) == 2 and check.dropped_share == 0.0
    assert check.needs_escalation() == []


def test_sides_from_flagged_speakers_are_marked():
    data = json.loads(answer())
    data["flags"] = [{"turn_id": "T2", "reason": "possible_minor"}]
    kept, _ = p2.check_sides(data, TURNS, SLUGS)
    assert kept[0]["flagged"] == "possible_minor"


def test_wrong_shape_is_a_parse_failure_not_a_crash():
    check = p2.check_answer(
        json.dumps(
            {"summary": "text", "sides": "none", "votes": {"a": 1}, "items": None}
        ),
        TURNS,
        SLUGS,
    )
    assert check.needs_escalation() == ["summary is required (title and text)"]
    nested = p2.check_answer(
        json.dumps(
            {"summary": {"title": "t", "text": "x", "stated_outcomes": "I1 passed"}}
        ),
        TURNS,
        SLUGS,
    )
    assert nested.needs_escalation() == ["summary.stated_outcomes is not a list"]


def test_summary_contradicting_votes_escalates():
    summary = {
        "title": "Council rejects resolution",
        "text": "The council voted it down.",
        "stated_outcomes": [{"item_id": "I1", "outcome": "failed"}],
    }
    check = p2.check_answer(answer(summary=summary), TURNS, SLUGS)
    assert check.needs_escalation() == ["summary says I1 'failed', votes give 'passed'"]


def test_missing_summary_and_bad_json_escalate():
    assert p2.check_answer(
        answer(summary={"title": "", "text": ""}), TURNS, SLUGS
    ).needs_escalation() == ["summary is required (title and text)"]
    bad = p2.check_answer("Sorry, here is a summary in prose.", TURNS, SLUGS)
    assert not bad.parsed and bad.needs_escalation()[0].startswith(
        "reply is not usable JSON"
    )


def test_items_without_a_vote_are_no_vote():
    data = json.loads(answer(items=[{"item_id": "I1"}, {"item_id": "I2"}]))
    outcomes, _ = p2.derive_outcomes(data)
    assert outcomes == {"I1": "passed", "I2": "no_vote"}


def test_estimate_and_cost():
    assert p2.estimate_usd("claude-haiku-5-5", 34_000, output_tokens=4_000) == 0.0054
    assert p2.estimate_usd("claude-sonnet-5-5", 34_000, output_tokens=4_000) == 0.108
    # the cap check uses the real output cap, so it is an upper bound
    assert p2.estimate_usd("claude-haiku-5-5", 34_000) == round(
        34_000 * 0.10 / 1e6 + p2.MAX_OUTPUT_TOKENS * 0.50 / 1e6, 5
    )
