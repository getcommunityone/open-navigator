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


# --- #3311: spoken tallies, roll calls opened as "call roll", voice votes with no opposition. Trimmed real captions. ---
ROLL_CALL_SPLIT = [  # Vr_4H8kdZdE, about 5130-5174 s
    (5131, ">> Okay. Any more comments?"),
    (5136, ">> Okay, Josiah, will you call roll on this"),
    (5138, "one?"),
    (5147, ">> Yes."),
    (5148, ">> Yes."),
    (5155, ">> Yes."),
    (5157, ">> No."),
    (5159, ">> Okay. This is"),
    (5160, ">> I wait I get to vote too."),
    (5167, ">> No."),
    (5169, ">> Okay. This is approved five to two and"),
    (5171, "it moves on to the city council for"),
    (5174, "final approval on this one."),
]
VOICE_NO_OPPOSITION = [  # bV46SU4-ZQs, about 1955-1972 s
    (1955, "available online through the hyperlink."),
    (1958, "Do we have a motion to adopt this"),
    (1960, "temporary moratorum?"),
    (1961, ">> I'll make a motion to adopt."),
    (1963, ">> I'll second."),
    (1964, ">> All in favor say I. I."),
    (1966, ">> Any opposed say nay."),
    (1969, ">> Hearing none. Motion carries."),
    (1971, "Item number five is to set a public"),
]


def real(rows):
    return [{"text": t, "start": float(s)} for s, t in rows]


def test_call_roll_on_this_one_with_spoken_tally_wins_over_counted_answers():
    (v,) = extract_votes(real(ROLL_CALL_SPLIT))
    assert v.result == "carried"
    assert (v.ayes, v.nays) == (5, 2)  # the answers count 3 and 2; the spoken tally wins
    assert v.no_opposition is None


def test_voice_vote_no_one_opposed():
    (v,) = extract_votes(real(VOICE_NO_OPPOSITION))
    assert v.result == "carried"
    assert v.no_opposition is True
    assert (v.ayes, v.nays) == (None, None)
    assert v.start_seconds == 1961.0  # the motion


def test_any_opposed_then_motion_carries_is_no_opposition():
    lines = [(4472, "motion and a second. So, all in favor"), (4474, "say I. I."),
             (4476, "Any opposed?"), (4478, "Motion carries."), (4480, "Next, we have ordinance")]  # fmt: skip
    (v,) = extract_votes(real(lines))
    assert v.result == "carried" and v.no_opposition is True


def test_heard_nay_means_opposition():
    lines = ["i move to approve the plan", "second", "all in favor aye", "any opposed say nay",
             "nay", "the motion carries", "next item"]  # fmt: skip
    (v,) = extract_votes(segs(lines))
    assert v.no_opposition is False


def test_silence_is_never_no_opposition():
    lines = ["i move to approve the plan", "second", "all in favor aye", "the motion carries", "next item"]
    (v,) = extract_votes(segs(lines))
    assert v.result == "carried" and v.no_opposition is None


def test_unanimous_without_asking_is_not_no_opposition():
    (v,) = extract_votes(segs(["i move to approve it", "second", "all in favor aye aye", "passes unanimously"]))
    assert v.unanimous is True and v.no_opposition is None


def test_spoken_result_tallies():
    for said, want in [
        ("motion to adopt second all in favor aye the ordinance passes 6 to 1", (6, 1)),
        ("motion to adopt second all in favor aye carried 4-0", (4, 0)),
        ("motion to adopt second all in favor aye motion passes five-two", (5, 2)),
        ("motion to adopt second all in favor aye this is approved five to two", (5, 2)),
    ]:
        (v,) = extract_votes([{"text": said, "start": 0.0}, {"text": "next", "start": 9.0}])
        assert (v.ayes, v.nays) == want, said


def test_stray_ratio_with_no_result_word_is_not_a_tally():
    said = "motion to adopt second all in favor aye any opposed the ratio is 5 to 2 for parking"
    (v,) = extract_votes([{"text": said, "start": 0.0}, {"text": "next", "start": 9.0}])
    assert (v.ayes, v.nays) == (None, None)


def test_roll_call_vote_counts_answers_without_spoken_tally():
    lines = ["i move to approve it", "second", "we have a roll call vote", "smith yes", "jones yes", "lee yes",
             "kim no", "the motion carries", "next item"]  # fmt: skip
    (v,) = extract_votes(segs(lines))
    assert (v.ayes, v.nays) == (3, 1)


def test_clerk_roll_call_six_ayes_zero_nays_still_reads_six_to_zero():
    rows = [  # 2NdCe_zpqJU, about 4497 s (names left out)
        (4497, "Madam President, I would move for"), (4498, "adoption of ordinance 26-2697."), (4503, "Second."),
        (4512, "Do we have any questions or comments"), (4514, "from the public?"),
        (4517, "All right, we've got uh, roll call vote."), (4520, "So, Madam Clerk, will you please call"),
        (4521, "the roll?"), (4523, "Council member A? Aye. Council"), (4524, "member B? Aye. Council member"),
        (4526, "C? Aye. Council member D? Aye."), (4529, "Council member E? Aye. Council"),
        (4531, "pro tem F? Aye. Uh, with a vote of"), (4534, "six ayes and zero nays, the motion"),
        (4536, "carries."), (4539, "Next, we have resolution number 8814-26."),
    ]  # fmt: skip
    (v,) = extract_votes(real(rows))
    assert v.result == "carried" and (v.ayes, v.nays) == (6, 0)
    assert v.start_seconds == 4497.0


def test_athens_for_yay_zero_nays_roll_call_is_four_to_zero():
    """#3230: Athens AL 2026-04-27 (eNWbpVhnGDk) — Whisper hears 'Four yeas' as 'For yay'."""
    rows = [
        (6100, "I move that we approve data centers as a conditional use in the M-2 district."),
        (6105, "Second."),
        (6110, "We will have a roll call vote."),
        (6120, "Mr. Cressey? Yes."),
        (6121, "Mrs. Golden? Yes."),
        (6122, "Mr. Lucas? Yes."),
        (6123, "And Mr. Seibert? Yes."),
        (6124, "For yay, zero nays."),
        (6125, "The motion carries."),
    ]
    (v,) = extract_votes(real(rows))
    assert v.result == "carried" and (v.ayes, v.nays) == (4, 0)
    assert "conditional use" in (v.motion_text or "")


def test_a_roll_answered_one_by_one_after_voting():
    """#5821: a zoning board's calls, in caption shape. A petition can fail with more yes votes than no."""
    lines = [
        "petition is two adults one vehicle probation one year voting Mr. Example. >> Yes.",
        ">> Yes. >> Yes. >> Yes. Yes. >> Petition is approved. >> Moving on to cases to be heard.",
        "four adults, two vehicles. Voting, Mr. Example. >> Yes. >> No. >> [clears throat] Yes.",
        ">> Yes. >> No. >> Petition fails. >> Thank you.",
    ]
    votes = extract_votes(segs(lines))
    assert [(v.vote_no, v.result, v.ayes, v.nays) for v in votes] == [(1, "carried", 5, 0), (2, "failed", 3, 2)]
    assert votes[0].start_seconds == 100.0


def test_voting_with_other_words_between_is_not_a_roll():
    text = "voting rights matter, yes. I said no, and yes we do. Yes. The petition is approved by many"
    assert not [v for v in extract_votes([{"text": text, "start": 0.0}, {"text": "ok", "start": 9.0}]) if v.ayes]
    # A roll said to be approved with more no than yes was misheard: no count.
    text = "voting. Yes. No. No. Petition is approved."
    assert not [v for v in extract_votes([{"text": text, "start": 0.0}, {"text": "ok", "start": 9.0}]) if v.ayes]
