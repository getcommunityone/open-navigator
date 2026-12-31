"""A meeting's page lists everything the meeting decided, not only what people argued over (#5821)."""
from __future__ import annotations

from api.meeting_actions import from_openpublica, from_recording, item_keys, openpublica_count, summary_titles, with_spoken_counts

SUMMARY = """# Example Zoning Board Meeting

### Discussion Items
- ZBA-113-26: Pat L. sought a special exception for a rental, continued from the prior month. She asked for four adults.
- **ZBA-116-26**: Sam R. sought a repair shop at 100 Main Street East. It would open Monday-Friday.
- ZBA-118-26: Kim T. sought a rental.

### Key Outcomes
- ZBA-113-26: Approved for two adults.
"""


def _op(key, outcome, text, yes=None, no=None, unanimous=False):
    return {"openpublica_meeting_vote_id": f"v-{key}", "item_label": text, "item_key": key, "outcome": outcome,
            "yes_count": yes, "no_count": no, "is_unanimous": unanimous, "outcome_text": text}


VOTES = [
    _op("113-26", "approved", "ZBA-113-26: Approved for two adults."),
    _op("116-26", "approved", "ZBA-116-26: Approved; no recorded opposition.", unanimous=True),
    _op("118-26", "failed", "ZBA-118-26: A motion to approve four adults failed 3-2.", 3, 2),
]


def _item(headline, outcome, vote=None):
    return {"event_uncontested_item_id": headline, "headline": headline, "outcome": outcome, "vote": vote}


def test_undebated_results_are_listed_with_the_vote_the_record_gives():
    got = from_recording([
        _item("Approve a paving contract", "Approved", "5-0"),
        _item("Accept a park grant", "Accepted", "unanimous voice vote"),
        _item("Table the sign ordinance", "Tabled", "Aye"),
    ])
    assert [(a.title, a.outcome, a.vote_yes, a.vote_no, a.vote_text) for a in got] == [
        ("Approve a paving contract", "Approved", 5, 0, None),
        ("Accept a park grant", "Accepted", None, None, "Unanimous"),
        ("Table the sign ordinance", "Tabled", None, None, None),
    ]
    assert {a.source for a in got} == {"recording"}


def test_what_decided_nothing_is_left_out():
    assert from_recording([
        _item("Hear the police report", "Received"),
        _item("Announce the parade", "Announced"),
        _item("Approve July 21, 2020 Regular Meeting Minutes", "Approved", "Aye"),
        _item("Approval of the agenda", "Approved"),
        _item("August 19th Special Board Meeting Minutes", "Approved", "7-0"),
        _item("Adjourn the meeting", "Approved"),
    ]) == []
    assert len(from_recording([_item("Approve Agenda Bill 19149: reservoir project", "Approved", "6-1")])) == 1
    # An agenda item is a real item, and a date is not a count.
    kept = from_recording([_item("Approve consent agenda items 4 through 9", "Approved", "on 12-16-26")])
    assert [(a.vote_yes, a.vote_no) for a in kept] == [(None, None)]


def test_open_publica_outcomes_say_what_the_case_was_and_skip_our_own_decision():
    decided = item_keys("The board voted on ZBA-118-26, a special exception for a rental, and the petition failed.")
    got = from_openpublica(VOTES, SUMMARY, decided, True)
    assert [(a.title, a.outcome, a.vote_text) for a in got] == [
        ("ZBA-113-26: Pat L. sought a special exception for a rental, continued from the prior month", "Approved", None),
        ("ZBA-116-26: Sam R. sought a repair shop at 100 Main Street East", "Approved", "Unanimous"),
    ]
    assert {a.source for a in got} == {"openpublica"}


def test_an_outcome_without_a_number_is_listed_only_when_we_hold_no_decision():
    row = _op(None, "approved", "The road contract was approved 4-1.", 4, 1)
    assert from_openpublica([row], SUMMARY, set(), True) == []
    assert [a.title for a in from_openpublica([row], None, set(), False)] == ["The road contract was approved 4-1"]


def test_a_missing_count_comes_from_the_same_case_and_the_same_result():
    said = "The board voted on ZBA-118-26 and the petition failed."
    assert openpublica_count(VOTES, "Denied (petition fails)", said) == (3, 2)
    assert openpublica_count(VOTES, "Approved", said) == (None, None)
    assert openpublica_count(VOTES, "Denied", "The board voted on the rental.") == (None, None)
    assert openpublica_count(VOTES, "Denied", "ZBA-118-26 and ZBA-113-26 failed.") == (None, None)


def test_titles_come_only_from_a_bullet_about_one_case():
    assert summary_titles("### Discussion Items\n- ZBA-1-26, 113-26 and 116-26: heard together.") == {}
    assert summary_titles("### Key Outcomes\n- 113-26: Approved.") == {}
    assert summary_titles(None) == {}


def test_counts_heard_in_the_recording_fill_in_only_when_every_result_agrees():
    def heard(*votes):
        return [{"result": r, "ayes": a, "nays": n} for r, a, n in votes]

    def counts(rows):
        return [(r["yes_count"], r["no_count"]) for r in rows]

    agrees = heard(("carried", 5, 0), ("carried", 5, 0), ("failed", 3, 2))
    assert counts(with_spoken_counts(VOTES, agrees)) == [(5, 0), (5, 0), (3, 2)]
    as_given = [(None, None), (None, None), (3, 2)]
    assert counts(with_spoken_counts(VOTES, agrees[:2])) == as_given
    assert counts(with_spoken_counts(VOTES, heard(("carried", 5, 0), ("failed", 2, 3), ("failed", 3, 2)))) == as_given
    assert counts(with_spoken_counts(VOTES, heard(("carried", 5, 0), ("carried", 5, 0), ("failed", 2, 3)))) == as_given


def test_a_count_that_contradicts_the_result_is_left_out():
    def row(outcome, vote):
        return {"event_uncontested_item_id": 1, "headline": "A street repair contract", "outcome": outcome, "vote": vote}

    counts = [(a.vote_yes, a.vote_no) for a in from_recording(
        [row("Adopted", "1-5"), row("Approved", "2-2 (tie broken by Chairman)"), row("Denied", "1-5"), row("Approved", "5-1")])]
    assert counts == [(None, None), (2, 2), (1, 5), (5, 1)]
