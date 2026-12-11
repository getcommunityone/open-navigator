"""Offline tests for the Pass 2 code checks (#3042): quotes, outcomes from votes, the required summary."""

import json

import pytest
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


def test_tally_decides_passed_or_failed_and_other_results_stand():
    # a carried motion to table is tabled, not passed
    assert p2.derive_outcome({"ayes": 5, "nays": 0, "result": "tabled"}) == (
        "tabled",
        None,
    )
    assert p2.derive_outcome({"ayes": 4, "nays": 1, "result": "withdrawn"}) == (
        "withdrawn",
        None,
    )
    # a stated result the tally contradicts: the tally's outcome, and a problem (a two-thirds rezoning that fails 4-3
    # can't be told from a misread by code, so it escalates and, if it still disagrees, goes to review)
    outcome, note = p2.derive_outcome({"ayes": 4, "nays": 3, "result": "failed"})
    assert outcome == "passed" and "contradicts the tally 4-3" in note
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
    assert check.needs_escalation() == [
        "votes is not a list (got dict)",
        "summary is required (title and text)",
    ]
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


# Pilot 12-10: Claude wrote bare labels ("S5") for transcript labels "s1:S5", and once cited the turn after the one
# holding a same-speaker quote. Six of seven dropped quotes were word for word in the cited turn.
SPLIT = p2.number_turns(
    [
        Turn(10, "s3:S1", "public", None, "When you egregiously break the rules like this, you don't get a slap on the wrist."),
        Turn(14, "s3:S1", "public", None, "Personally, I'm not in favor."),
        Turn(20, "s3:S2", "official", None, "Thank you. When you break the rules you lose the permit, that's the ordinance."),
    ]
)


def _side(label, turn_id, quote, side="against"):
    return {"proposition_slug": "data-centers.p1-allow", "speaker_label": label, "side": side, "turn_id": turn_id, "quote": quote}


def test_bare_speaker_label_is_accepted_and_replaced_by_the_full_one():
    kept, dropped = p2.check_sides({"sides": [_side("S1", "T1", "you don't get a slap on the wrist")]}, SPLIT, SLUGS)
    assert not dropped and kept[0]["speaker_label"] == "s3:S1"


def test_bare_label_of_another_speaker_is_still_rejected():
    _, dropped = p2.check_sides({"sides": [_side("S2", "T1", "you don't get a slap on the wrist")]}, SPLIT, SLUGS)
    assert dropped[0]["reason"] == "speaker is not the speaker of that turn"


def test_quote_in_the_neighbouring_turn_of_the_same_speaker_is_repointed():
    kept, dropped = p2.check_sides({"sides": [_side("s3:S1", "T2", "you don't get a slap on the wrist")]}, SPLIT, SLUGS)
    assert not dropped
    assert kept[0]["turn_id"] == "T1" and kept[0]["turn_corrected_from"] == "T2" and kept[0]["t0_sec"] == 10


def test_quote_in_a_neighbouring_turn_of_another_speaker_is_not_borrowed():
    # T3 is the official; a public side can't take its words even though they sit next to the cited turn.
    _, dropped = p2.check_sides({"sides": [_side("s3:S1", "T2", "you lose the permit, that's the ordinance")]}, SPLIT, SLUGS)
    assert dropped[0]["reason"] == "quote not found in that turn"


def test_flag_follows_a_bare_label_and_a_repointed_turn():
    data = {"sides": [_side("S1", "T2", "you don't get a slap on the wrist")], "flags": [{"turn_id": "T2", "reason": "individual_case"}]}
    kept, _ = p2.check_sides(data, SPLIT, SLUGS)
    assert kept[0]["flagged"] == "individual_case"


def test_label_with_role_tag_or_wrong_slice_is_read_by_speaker_number():
    for written in ("S1 (public; Etter)", "s9:S1", "s3:S1 (public)"):
        kept, dropped = p2.check_sides({"sides": [_side(written, "T1", "you don't get a slap on the wrist")]}, SPLIT, SLUGS)
        assert not dropped, written
        assert kept[0]["speaker_label"] == "s3:S1" and kept[0]["label_written"] == written
    _, dropped = p2.check_sides({"sides": [_side("S2 (official)", "T1", "you don't get a slap on the wrist")]}, SPLIT, SLUGS)
    assert dropped[0]["reason"] == "speaker is not the speaker of that turn"


# Review finding 4: the outcome is checked against the tally, independently of what the model says happened.


def _vote_answer(ayes, nays, result, stated=None):
    summary = {
        "title": "Council votes on data center resolution",
        "text": "The council voted on Resolution 2026-14.",
        "stated_outcomes": [] if stated is None else [{"item_id": "I1", "outcome": stated}],
    }
    votes = [{"item_id": "I1", "turn_id": "T3", "ayes": ayes, "nays": nays, "result": result}]
    return answer(summary=summary, votes=votes)


def test_passed_on_a_losing_tally_escalates():
    check = p2.check_answer(_vote_answer(2, 5, "passed"), TURNS, SLUGS)
    assert check.outcomes == {"I1": "failed"}
    reasons = check.needs_escalation()
    assert len(reasons) == 1 and "contradicts the tally 2-5" in reasons[0]


def test_passed_on_a_winning_tally_is_fine():
    check = p2.check_answer(_vote_answer(5, 2, "passed", stated="passed"), TURNS, SLUGS)
    assert check.outcomes == {"I1": "passed"} and check.needs_escalation() == []


def test_without_a_tally_the_stated_result_is_kept():
    for result in ("passed", "failed", "tabled"):
        check = p2.check_answer(_vote_answer(None, None, result), TURNS, SLUGS)
        assert check.outcomes == {"I1": result} and check.needs_escalation() == []


def test_summary_echoing_the_contradicted_result_is_also_caught():
    reasons = p2.check_answer(_vote_answer(2, 5, "passed", stated="passed"), TURNS, SLUGS).needs_escalation()
    assert any("contradicts the tally" in r for r in reasons)
    assert any("summary says I1 'passed', votes give 'failed'" in r for r in reasons)


def test_a_vote_on_an_unlisted_item_is_a_problem_not_an_outcome():
    data = json.loads(answer(votes=[
        {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"},
        {"item_id": "I9", "turn_id": "T3", "ayes": 5, "nays": 0, "result": "passed"},
    ]))
    outcomes, notes = p2.derive_outcomes(data)
    assert outcomes == {"I1": "passed"}
    assert notes == ["vote on I9, which is not in items"]
    check = p2.check_answer(json.dumps(data), TURNS, SLUGS)
    assert check.needs_escalation() == ["vote on I9, which is not in items"]


def test_prices_come_from_prices_yaml():
    from llm.usage.prices import load_prices

    for model in (p2.DEFAULT_MODEL, p2.ESCALATION_MODEL):
        entry = load_prices()["models"][model]["interactive"]
        assert p2.rates(model) == (entry["input_usd_per_1m"], entry["output_usd_per_1m"])
    assert not hasattr(p2, "PRICES")


def test_same_speaker_compares_only_the_speaker_number():
    assert p2.same_speaker("S8 (public; Ken Austin)", "s2:S8")
    assert p2.same_speaker("s1:S8", "s2:S8")  # a different slice's S8 passes here; check_sides pins the turn
    assert not p2.same_speaker("s2:S9", "s2:S8")
    assert not p2.same_speaker("", "s2:S8")


# --- the tally decides; anything it can't confirm escalates (review refutation, 12-10) -----------------------------


@pytest.mark.parametrize(
    ("vote", "outcome", "note_has"),
    [
        ({"ayes": 5, "nays": 2, "result": "motion failed"}, "passed", "is not one of"),
        ({"ayes": 4, "nays": 3, "result": "failed (two-thirds required)"}, "passed", "is not one of"),
        ({"ayes": 5, "nays": 2, "result": "failed for lack of a second"}, "passed", "is not one of"),
        ({"ayes": 5, "nays": 2, "result": "no_vote"}, "passed", "'no_vote' has a tally 5-2"),
        ({"ayes": 2, "nays": 5, "result": "tabled"}, "unclear", "did not carry"),
        ({"ayes": 1, "nays": 6, "result": "continued"}, "unclear", "did not carry"),
        ({"ayes": 0, "nays": 7, "result": "withdrawn"}, "unclear", "did not carry"),
        ({"ayes": "2", "nays": "5", "result": "passed"}, "failed", "contradicts the tally 2-5"),
        ({"ayes": 2.0, "nays": 5.0, "result": "passed"}, "failed", "contradicts the tally 2-5"),
        ({"ayes": "two", "nays": 5, "result": "passed"}, "passed", "is not a count"),
        ({"ayes": True, "nays": 0, "result": "passed"}, "passed", "is not a count"),
    ],
)
def test_a_result_the_tally_cannot_confirm_is_a_problem(vote, outcome, note_has):
    got, note = p2.derive_outcome(vote)
    assert got == outcome
    assert note is not None and note_has in note


@pytest.mark.parametrize(
    ("vote", "outcome"),
    [
        ({"ayes": 5, "nays": 0, "result": "tabled"}, "tabled"),
        ({"ayes": 5, "nays": 2, "result": "passed"}, "passed"),
        ({"ayes": "5", "nays": "2", "result": "approved"}, "passed"),
        ({"ayes": 5, "nays": 2, "result": None}, "passed"),
        ({"ayes": 5, "nays": 2, "result": ""}, "passed"),
        ({"ayes": 2, "nays": 2, "result": "unclear"}, "failed"),
    ],
)
def test_a_result_the_tally_confirms_or_fills_is_fine(vote, outcome):
    assert p2.derive_outcome(vote) == (outcome, None)


def test_motion_failed_on_a_winning_tally_escalates_the_answer():
    reasons = p2.check_answer(_vote_answer(5, 2, "motion failed"), TURNS, SLUGS).needs_escalation()
    assert any("'motion failed' is not one of" in r for r in reasons)


# --- review round 4 (12-10): votes of the wrong shape or that disagree are problems, never passed silently ---------


def test_two_votes_on_one_item_that_disagree_escalate_and_leave_it_unclear():
    data = json.loads(answer(votes=[
        {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"},
        {"item_id": "I1", "turn_id": "T3", "ayes": 1, "nays": 5, "result": "failed"},
    ]))
    outcomes, notes = p2.derive_outcomes(data)
    assert outcomes == {"I1": "unclear"}
    assert notes == ["I1: 2 votes disagree (passed, failed)"]
    assert "I1: 2 votes disagree (passed, failed)" in p2.check_answer(json.dumps(data), TURNS, SLUGS).needs_escalation()


def test_two_votes_on_one_item_that_agree_are_fine():
    data = json.loads(answer(votes=[
        {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"},
        {"item_id": "I1", "turn_id": "T3", "ayes": 6, "nays": 0, "result": "passed"},
    ]))
    assert p2.derive_outcomes(data) == ({"I1": "passed"}, [])
    assert p2.check_answer(json.dumps(data), TURNS, SLUGS).needs_escalation() == []


def test_a_vote_that_is_not_an_object_escalates():
    data = json.loads(answer(votes=[
        {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"},
        "I1 passed 5-1",
    ]))
    outcomes, notes = p2.derive_outcomes(data)
    assert outcomes == {"I1": "passed"}
    assert notes == ["vote 2 is not an object (got str)"]
    assert p2.check_answer(json.dumps(data), TURNS, SLUGS).needs_escalation() == ["vote 2 is not an object (got str)"]


def test_votes_given_as_a_dict_escalate():
    data = json.loads(answer(votes={"I1": {"turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"}}))
    outcomes, notes = p2.derive_outcomes(data)
    assert outcomes == {"I1": "no_vote"}  # nothing in the dict is read
    assert notes == ["votes is not a list (got dict)"]
    reasons = p2.check_answer(json.dumps(data), TURNS, SLUGS).needs_escalation()
    assert "votes is not a list (got dict)" in reasons


def test_next_action_follows_one_rule():
    from llm.claude import meeting_pass2 as p2

    ok = p2.Pass2Check(parsed=True)
    bad = p2.Pass2Check(parsed=True, summary_problems=["summary is required (title and text)"])
    H, S = p2.DEFAULT_MODEL, p2.ESCALATION_MODEL

    def a(model, check, retry=None, api=None):
        return {"model": model, "check": check, "retry_reason": retry, "api_error": api}

    assert p2.next_action([a(H, ok)]) == ("done", None)
    assert p2.next_action([a(H, bad)]) == ("escalate", S)
    assert p2.next_action([a(H, bad)], no_escalate=True) == ("done", None)
    assert p2.next_action([a(S, bad)]) == ("done", None)
    assert p2.next_action([a(H, p2.Pass2Check(parsed=False), retry="network")]) == ("retry", H)
    assert p2.next_action([a(H, p2.Pass2Check(parsed=False), "network"), a(H, p2.Pass2Check(parsed=False), "network")]) == ("stop", None)
    assert p2.next_action([a(H, p2.Pass2Check(parsed=False), "network"), a(H, bad)]) == ("escalate", S)
    assert p2.next_action([a(H, p2.Pass2Check(parsed=False), api="BadRequestError: credit")]) == ("stop", None)
    # a transport failure on Sonnet is retried on Sonnet
    assert p2.next_action([a(H, bad), a(S, p2.Pass2Check(parsed=False), "network")]) == ("retry", S)


def test_only_transport_empty_and_unparseable_replies_are_retried():
    from llm.claude import meeting_pass2 as p2

    unparsed = p2.check_answer("no json here", [], set())
    assert unparsed.unparseable and p2.retry_reason(unparsed, transport_error=False) == p2.RETRY_UNPARSEABLE
    assert p2.retry_reason(p2.Pass2Check(parsed=False), transport_error=True) == p2.RETRY_NETWORK
    assert p2.retry_reason(p2.Pass2Check(parsed=False), transport_error=False, empty=True) == p2.RETRY_EMPTY
    shape = p2.check_answer('{"sides": 5, "votes": [1]}', [], set())
    assert p2.retry_reason(shape, transport_error=False) is None
