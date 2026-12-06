"""#1999: votes found in caption-shaped transcript text. Pure Python: no database, no network."""

from llm.votes.extract_votes import MOTION_MAX, PASSAGE_MAX, extract_votes


def segs(lines, step=6.0, start=100.0):
    return [{"text": t, "start": start + i * step} for i, t in enumerate(lines)]


def test_carried_with_numeric_tally_and_timed_start():
    lines = [
        ">> next up is the budget amendment for the library roof",
        "i move to approve the budget amendment as presented",
        "second",
        "any further discussion all in favor say aye aye",
        "any opposed the motion carries 5-2",
        "moving on to the next item",
    ]
    votes = extract_votes(segs(lines))
    assert len(votes) == 1
    v = votes[0]
    assert v.vote_no == 1
    assert v.result == "carried"
    assert (v.ayes, v.nays) == (5, 2)
    assert v.unanimous is None
    assert v.motion_text == "i move to approve the budget amendment as presented"
    assert v.start_seconds == 106.0  # the segment holding the motion
    assert "motion carries 5-2" in v.call_text
    assert len(v.call_text) <= 400 and len(v.passage) <= PASSAGE_MAX


def test_spelled_out_five_to_two():
    text = "motion to adopt the ordinance second all those in favor aye the motion passes five to two"
    (v,) = extract_votes(
        [{"text": text, "start": 0.0}, {"text": "next item", "start": 9.0}]
    )
    assert v.result == "carried"
    assert (v.ayes, v.nays) == (5, 2)


def test_ayes_and_nays_words():
    text = "motion to table it all in favor 4 ayes 1 nay the motion carries"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "ok", "start": 5.0}])
    assert (v.ayes, v.nays) == (4, 1)


def test_failed_motion():
    lines = [
        "i move to deny the rezoning request",
        "second",
        "all in favor aye all opposed nay",
        "the motion fails three to four",
    ]
    (v,) = extract_votes(segs(lines))
    assert v.result == "failed"
    assert (v.ayes, v.nays) == (3, 4)


def test_tally_contradicting_result_is_dropped():
    # "the motion carries" with a "2 to 5" nearby cannot be this vote's tally: no guess.
    text = "all in favor aye the motion carries it was two to five on the earlier amendment"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 4.0}])
    assert v.result == "carried"
    assert (v.ayes, v.nays) == (None, None)


def test_unanimous():
    lines = [
        "motion to approve the consent agenda",
        "second",
        "all in favor aye aye the motion passes unanimously",
    ]
    (v,) = extract_votes(segs(lines))
    assert v.result == "carried"
    assert v.unanimous is True
    assert (v.ayes, v.nays) == (None, None)  # unanimous is said; no count is invented


def test_roll_call_counted():
    lines = [
        "i make a motion to approve the contract with the vendor",
        "second",
        "roll call please",
        (
            "councilmember smith aye councilmember jones aye councilmember brown nay "
            "councilmember lee aye mayor davis aye the motion carries"
        ),
    ]
    (v,) = extract_votes(segs(lines))
    assert v.result == "carried"
    assert (v.ayes, v.nays) == (4, 1)


def test_roll_call_inconsistent_with_result_is_null():
    text = "roll call smith nay jones nay brown nay lee aye the motion carries"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 3.0}])
    assert (v.ayes, v.nays) == (None, None)


def test_no_result_said_is_not_stated():
    lines = [
        "i move to approve the minutes",
        "second",
        "all in favor",
        "aye",
        "okay thank you now the next item on the agenda is the police report from chief adams",
    ]
    (v,) = extract_votes(segs(lines))
    assert v.result == "not_stated"
    assert (v.ayes, v.nays, v.abstentions, v.unanimous) == (None, None, None, None)


def test_call_and_result_spoken_twice_is_one_row():
    lines = [
        "motion to approve item four second",
        "all in favor say aye",
        "aye",
        "any opposed",
        "the motion carries four to zero",
    ]
    votes = extract_votes(segs(lines))
    assert len(votes) == 1
    assert (votes[0].ayes, votes[0].nays) == (4, 0)


def test_two_votes_are_numbered_by_position():
    lines = [
        "i move to approve the minutes second all in favor aye the motion carries",
        "we will now hear the next item a lot of public comment about parking and long stories "
        * 8,
        "i move to adjourn second all in favor aye the motion carries unanimously",
    ]
    votes = extract_votes(segs(lines))
    assert [v.vote_no for v in votes] == [1, 2]
    assert votes[0].start_seconds < votes[1].start_seconds
    assert votes[1].unanimous is True


def test_abstention():
    text = "motion to approve second all in favor the motion carries four to zero with one abstention"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 9.0}])
    assert v.abstentions == 1


def test_duration_is_not_a_tally():
    text = "speakers get 3 to 5 minutes all in favor of that aye"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 9.0}])
    assert (v.ayes, v.nays) == (None, None)
    assert v.result == "not_stated"


def test_bare_passed_in_discussion_is_not_a_vote():
    assert (
        extract_votes(
            [
                {
                    "text": "the grant passed last year and the rule failed to help",
                    "start": 0.0,
                }
            ]
        )
        == []
    )


def test_untimed_raw_text_has_no_start_seconds():
    text = "i move to approve second all in favor aye the motion carries"
    (v,) = extract_votes([{"text": text, "start": 0.0}], timed=False)
    assert v.start_seconds is None


def test_so_moved_takes_the_preceding_item():
    lines = [
        "we need a motion to accept the treasurer report",
        "so moved",
        "second",
        "all in favor aye the motion carries",
    ]
    (v,) = extract_votes(segs(lines))
    assert v.motion_text is not None and v.motion_text.startswith("motion to accept")


def test_motion_text_is_capped():
    long_motion = "i move to approve " + "the very long resolution " * 35
    lines = [long_motion, "all in favor aye the motion carries"]
    (v,) = extract_votes(segs(lines))
    assert v.motion_text is not None and len(v.motion_text) <= MOTION_MAX


def test_privacy_pre_screen_applied_to_kept_text():
    # A case number in the motion: the motion text is not kept; the vote is.
    lines = [
        "i move to dismiss case number 2024-1234 against the resident",
        "second",
        "all in favor aye the motion carries",
    ]
    (v,) = extract_votes(segs(lines))
    assert v.motion_text is None
    assert "2024-1234" not in v.passage
    assert v.result == "carried"


def test_privacy_drops_vote_when_the_call_itself_is_flagged():
    text = "all in favor of the case no. 22-cv-4567 settlement aye the motion carries"
    assert (
        extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 5.0}]) == []
    )


def test_bare_ratio_without_a_result_is_not_a_tally():
    text = "all in favor 8 to 8 second discussion on the next one"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 9.0}])
    assert (v.result, v.ayes, v.nays) == ("not_stated", None, None)


def test_spoken_vote_ratio_without_a_result_word():
    text = "all in favor aye the vote is five to two"
    (v,) = extract_votes([{"text": text, "start": 0.0}, {"text": "x", "start": 9.0}])
    assert (v.result, v.ayes, v.nays) == ("not_stated", 5, 2)
