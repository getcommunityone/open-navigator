"""ingestion.meetings.attendance (#2482): members named with a title in minutes and roll calls. Text written for the test."""

from __future__ import annotations

from ingestion.meetings import attendance as rc

MINUTES = """CITY OF SAMPLETON
REGULAR MEETING MINUTES

Present: Mayor Ann Cole, Council Members Bo Diaz, Cy Ford and Dee O'Hara; Commissioner Ed McKay Jr.
Absent: Council Member Flo Grant
Staff present: City Clerk Gus Hill, Ivy Jones

Call to order at 6:00 PM.
"""


def _by_key(rows):
    return {r.member_name_key: r for r in rows}


def test_present_list_with_titles_carried_over():
    rows = _by_key(rc.from_minutes(MINUTES))
    assert set(rows) == {"ann cole", "bo diaz", "cy ford", "dee ohara", "ed mckay"}
    assert rows["ann cole"].title == "Mayor"
    assert (
        rows["bo diaz"].title
        == rows["cy ford"].title
        == rows["dee ohara"].title
        == "Council Member"
    )
    assert rows["ed mckay"].title == "Commissioner"
    assert all(
        r.source == "minutes" and r.extractor_version == rc.EXTRACTOR_VERSION
        for r in rows.values()
    )


def test_absent_and_staff_lists_are_not_read():
    keys = set(_by_key(rc.from_minutes(MINUTES)))
    assert "flo grant" not in keys
    assert "gus hill" not in keys and "ivy jones" not in keys


def test_char_offset_points_at_the_matched_text():
    for r in rc.from_minutes(MINUTES):
        assert (
            MINUTES[r.char_offset : r.char_offset + len(r.matched_text)]
            == r.matched_text
        )


def test_a_name_with_no_title_is_never_taken():
    rows = rc.from_minutes("Members present: Jo Park, Kim Lee, Mayor Lou Moss\n\n")
    assert set(_by_key(rows)) == {"lou moss"}


def test_members_present_were_heading():
    rows = rc.from_minutes(
        "Members Present were: Chairman Ray Ortiz, Vice Chair Sue Vance\nAlso present: Tim Webb\n"
    )
    by = _by_key(rows)
    assert by["ray ortiz"].title == "Chair"
    assert by["sue vance"].title == "Vice Chair"
    assert "tim webb" not in by


def test_transcript_roll_call_needs_an_answer():
    text = (
        "Madam clerk, please call the roll. Councilmember Casey? >> Here. Councilmember Patel. >> Present. "
        "Mayor Brooks. Here. I spoke with Commissioner Smith yesterday about the road."
    )
    by = _by_key(rc.from_transcript(text))
    assert set(by) == {"casey", "patel", "brooks"}
    assert by["casey"].title == "Council Member"
    assert by["brooks"].title == "Mayor"
    assert all(r.source == "transcript" for r in by.values())
    for r in by.values():
        assert (
            text[r.char_offset : r.char_offset + len(r.matched_text)] == r.matched_text
        )


def test_self_introduced_residents_are_not_members():
    text = "My name is Leah Mason and I live on Elm. I'm here to speak about the park. Present company excluded."
    assert rc.from_transcript(text) == []
    assert rc.from_minutes(text) == []


def test_one_row_per_member_per_meeting():
    rows = rc.from_transcript("Commissioner Diaz? Here. ... Commissioner Diaz? Here.")
    assert len(rows) == 1


def test_name_key():
    assert rc.name_key("Dee O'Hara") == "dee ohara"
    assert rc.name_key("  Ed   McKay ") == "ed mckay"


def test_staff_in_a_present_list_do_not_inherit_a_member_title():
    rows = rc.from_minutes(
        "Present: Council Members Al Bee and Cal Dee, Planner Joe Smith, City Attorney Ed Fox\n\n"
    )
    assert set(_by_key(rows)) == {"al bee", "cal dee"}


# --- bronze writer and per-file loader -----------------------------------------------------------------------------

import json
from datetime import datetime, timezone

import pytest

TRANSCRIPT = "Clerk: Mayor Cole? >> Here. Council Member Diaz? >> Present. Commissioner Lee? >> Here."


class _Conn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, object]] = []
        self.commits = 0

    def cursor(self):
        conn = self

        class _Cur:
            def execute(self, sql, params=None) -> None:
                conn.executed.append((sql, params))

            def close(self) -> None:
                pass

        return _Cur()

    def commit(self) -> None:
        self.commits += 1


def test_minutes_win_and_roll_call_surnames_do_not_duplicate_members():
    rows = _by_key(rc.members_for_meeting(MINUTES, TRANSCRIPT))
    # "Mayor Cole" and "Council Member Diaz" in the roll call are Ann Cole and Bo Diaz from the minutes
    assert "cole" not in rows and "diaz" not in rows
    assert rows["ann cole"].source == "minutes"
    # a member only the roll call names is added from the transcript
    assert rows["lee"].source == "transcript" and rows["lee"].title == "Commissioner"


def test_members_for_meeting_reads_either_source_alone():
    assert {r.member_name_key for r in rc.members_for_meeting(transcript=TRANSCRIPT)} == {"cole", "diaz", "lee"}
    assert rc.members_for_meeting() == []


def test_write_attendance_upserts_one_row_per_member():
    conn = _Conn()
    when = datetime(2026, 12, 16, tzinfo=timezone.utc)
    members = rc.members_for_meeting(MINUTES, TRANSCRIPT)
    n = rc.write_attendance(
        conn, meeting_id="m1", members=members, source_url="https://example.gov/minutes.pdf", fetched_at=when
    )
    assert n == len(members) == 6 and conn.commits == 1
    assert "CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_attendance" in conn.executed[0][0]
    assert "PRIMARY KEY (meeting_id, member_name_key)" in conn.executed[0][0]
    rows = [p for _, p in conn.executed[1:]]
    assert {r["meeting_id"] for r in rows} == {"m1"}
    assert {r["extractor_version"] for r in rows} == {rc.EXTRACTOR_VERSION}
    assert rows[0]["source_url"] == "https://example.gov/minutes.pdf" and rows[0]["fetched_at"] == when


def test_write_attendance_refuses_a_missing_meeting_id_or_unknown_source():
    with pytest.raises(ValueError):
        rc.write_attendance(_Conn(), meeting_id=" ", members=[], source_url=None, fetched_at=datetime.now(timezone.utc))
    bad = rc.RollCallMember("Ann Cole", "ann cole", "Mayor", "video", "Mayor Ann Cole", 0)
    with pytest.raises(ValueError):
        rc.write_attendance(_Conn(), meeting_id="m", members=[bad], source_url=None, fetched_at=datetime.now(timezone.utc))


def test_cli_dry_run_prints_rows_and_writes_nothing(tmp_path, capsys, monkeypatch):
    minutes = tmp_path / "minutes.txt"
    minutes.write_text(MINUTES)
    monkeypatch.setitem(__import__("sys").modules, "psycopg2", None)  # a dry run must never connect
    assert rc.main(["--meeting-id", "m1", "--minutes", str(minutes)]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert {r["member_name_key"] for r in rows} == {"ann cole", "bo diaz", "cy ford", "dee ohara", "ed mckay"}
    assert {r["meeting_id"] for r in rows} == {"m1"}


def test_cli_needs_a_file():
    with pytest.raises(SystemExit):
        rc.main(["--meeting-id", "m1"])
