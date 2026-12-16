"""#3299: roll calls from clerk minutes and spoken roll calls, by rules only. No network, no database, no model.

The minutes texts below are written in the layouts clerks use; names other than the officials the issue names are
placeholders, not real officials.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from ingestion.meetings import roll_call as rc
from ingestion.meetings.roll_call import RollCallVote


def _by_name(votes: list[RollCallVote]) -> dict[str, str]:
    return {v.official_name: v.vote for v in votes}


def test_birmingham_item_43_shape_8_to_1_williams_no() -> None:
    # The issue's known answer: Birmingham, 2026-02-03, Item 43 passed 8-1 with Councilor Williams voting no.
    text = (
        "ITEM 43. A Resolution approving the agreement ...\n"
        "The resolution was adopted by the following vote:\n"
        "AYES: Councilors Adams, Baker, Clark, Davis, Evans, Foster, Green and Hill\n"
        "NAYS: Councilor Williams\n"
        "ABSTAINED: None\n"
        "ABSENT: None\n"
    )
    votes = rc.parse_minutes_roll_call(text)
    assert rc.tally(votes) == (8, 1)
    assert _by_name(votes)["Williams"] == "no"
    assert rc.matches_tally(votes, 8, 1)
    assert all(v.basis == "minutes_list" for v in votes)


def test_labelled_lists_on_one_line_with_counts_and_abstain_absent_recused() -> None:
    text = (
        "Motion carried. Yeas (3): Commissioner Smith, Commissioner Jones; Commissioner O'Neil. "
        "Nays (1): Commissioner Lee. Abstain: Mr. Park. Absent: Dr. Rivera. Recused: Commissioner Vance."
    )
    got = _by_name(rc.parse_minutes_roll_call(text))
    assert got == {
        "Smith": "yes",
        "Jones": "yes",
        "O'Neil": "yes",
        "Lee": "no",
        "Park": "abstain",
        "Rivera": "absent",
        "Vance": "recused",
    }


def test_none_and_zero_lists_add_nobody() -> None:
    text = "AYES: Trustee Adams, Trustee Baker. NAYS: None. ABSENT: -0-."
    assert rc.tally(rc.parse_minutes_roll_call(text)) == (2, 0)


def test_one_name_per_line_roll() -> None:
    text = "Roll call vote on the motion:\nCouncilmember Adams ........ Aye\nBaker: Yes\nCouncil Member Clark   No\nDavis - Abstain\n"
    got = _by_name(rc.parse_minutes_roll_call(text))
    assert got == {"Adams": "yes", "Baker": "yes", "Clark": "no", "Davis": "abstain"}
    assert {v.basis for v in rc.parse_minutes_roll_call(text)} == {"minutes_line"}


def test_spoken_roll_call_inside_one_caption() -> None:
    turns = [
        "Madam clerk, please call the roll. Councilor Adams? Yes. Councilor Baker? Aye. Councilor Williams? No. Councilor Clark? Abstain."
    ]
    got = _by_name(rc.parse_spoken_roll_call(turns))
    assert got == {"Adams": "yes", "Baker": "yes", "Williams": "no", "Clark": "abstain"}


def test_spoken_roll_call_across_turns() -> None:
    turns = [
        "Commissioner Smith?",
        "Yes.",
        "Commissioner Lee?",
        "No, and I want to explain why.",
        "Commissioner Park?",
        "I'm not sure yet.",
    ]
    votes = rc.parse_spoken_roll_call(turns)
    # Only a turn that is the answer alone counts: "No, and I want to explain why." is a sentence, not a vote.
    assert _by_name(votes) == {"Smith": "yes"}
    assert {v.basis for v in votes} == {"spoken_turns"}


def test_a_name_listed_twice_counts_once() -> None:
    votes = rc.parse_minutes_roll_call("AYES: Adams, Baker, Adams. NAYS: Clark.")
    assert rc.tally(votes) == (2, 1)


def test_prose_without_a_roll_call_gives_nothing() -> None:
    assert (
        rc.parse_minutes_roll_call(
            "The council discussed the data center at length and took no action."
        )
        == []
    )
    assert rc.parse_spoken_roll_call(["That vote should be up. Item 43 passes."]) == []


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        ("Councilor Williams", "Williams"),
        ("Council President Pro Tem Abbott", "Abbott"),
        ("Williams (via phone)", "Williams"),
        ("None", None),
        ("Aye", None),
        ("van der Berg", None),
    ],
)
def test_clean_name(raw: str, want: str | None) -> None:
    assert rc.clean_name(raw) == want


class _Conn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.commits = 0

    def cursor(self):
        conn = self

        class _Cur:
            def execute(self, sql: str, params: Any = None) -> None:
                conn.executed.append((sql, params))

            def close(self) -> None:
                pass

        return _Cur()

    def commit(self) -> None:
        self.commits += 1


def test_write_roll_call_upserts_one_row_per_official() -> None:
    conn = _Conn()
    when = datetime(2026, 12, 15, tzinfo=timezone.utc)
    votes = [
        RollCallVote("Adams", "yes", "minutes_list"),
        RollCallVote("Williams", "no", "minutes_list"),
    ]
    n = rc.write_roll_call(
        conn,
        meeting_key="openpublica:m1",
        item_key="43",
        votes=votes,
        source_url="https://example.gov/minutes.pdf",
        fetched_at=when,
    )
    assert n == 2 and conn.commits == 1
    assert (
        "CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_roll_call"
        in conn.executed[0][0]
    )
    rows = [p for _, p in conn.executed[1:]]
    assert [(r["official_name"], r["vote"]) for r in rows] == [
        ("Adams", "yes"),
        ("Williams", "no"),
    ]
    assert rows[0]["meeting_key"] == "openpublica:m1" and rows[0]["item_key"] == "43"


def test_write_roll_call_refuses_an_unknown_vote() -> None:
    with pytest.raises(ValueError):
        rc.write_roll_call(
            _Conn(),
            meeting_key="m",
            item_key="i",
            votes=[RollCallVote("Adams", "maybe", "minutes_list")],
            source_url=None,
            fetched_at=datetime.now(timezone.utc),
        )


@pytest.mark.parametrize(
    "turns",
    [
        ["Mayor Smith, yes we can do that."],
        ["Councilor Jones, no problem, we will handle it."],
        ["Chair Lee, yeah I think so"],
        ["Mayor Smith?", "Yes we can."],
        ["Member Jones?", "No, I disagree with that."],
    ],
)
def test_ordinary_speech_is_not_a_vote(turns: list[str]) -> None:
    assert rc.parse_spoken_roll_call(turns) == []


def test_suffixes_and_initials_stay_with_their_name() -> None:
    got = _by_name(
        rc.parse_minutes_roll_call("AYES: J. Smith, Baker and Lee, Jr. NAYS: None")
    )
    assert got == {"J. Smith": "yes", "Baker": "yes", "Lee, Jr": "yes"}


def test_a_list_stops_at_the_line_break_unless_it_continues() -> None:
    got = _by_name(
        rc.parse_minutes_roll_call(
            "AYES: Adams, Baker, Lee\nMotion carried\nNAYS: None"
        )
    )
    assert got == {"Adams": "yes", "Baker": "yes", "Lee": "yes"}
    got = _by_name(
        rc.parse_minutes_roll_call(
            "AYES: Adams, Baker,\nLee and Cruz\nThe motion carried."
        )
    )
    assert got == {"Adams": "yes", "Baker": "yes", "Lee": "yes", "Cruz": "yes"}


def test_a_label_word_inside_prose_is_not_a_list() -> None:
    assert (
        rc.parse_minutes_roll_call(
            "The council voted in favor: Adams and Baker, with Lee against: Cruz."
        )
        == []
    )


def test_agenda_lines_are_not_officials() -> None:
    assert rc.parse_minutes_roll_call("Public Comment: No\nMotion: Yes\n") == []


def test_a_name_with_two_different_votes_is_dropped() -> None:
    assert rc.parse_spoken_roll_call(["Mayor Smith? Yes.", "Mayor Smith? No."]) == []
