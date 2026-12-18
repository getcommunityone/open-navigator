"""The daily coverage email (#4445): what it says, never a made-up 0, and how --date is read."""

from __future__ import annotations

import argparse
from datetime import date

import pytest
from core_lib import coverage_report as c

DAY = date(2026, 12, 17)
BEFORE_DAY = date(2026, 12, 16)


def snap(**values):
    """``snap(with_website=(100, 20, 5))`` is the national row for city, town and county."""
    out = {}
    for measure, triple in values.items():
        for kind, value in zip(c.KINDS, triple, strict=True):
            out[("US", kind, measure)] = value
    return out


def test_a_missing_value_says_not_available_never_zero():
    today = snap(with_website=(None, 20, 5))
    assert c.cell(today, {}, ("US", "city", "with_website"))[0] == "not available"
    assert (
        c.cell(today, {}, ("US", "city", "with_video"))[0] == "not available"
    )  # not stored at all
    assert c.number(0) == "0"


def test_change_signs_and_no_change():
    assert c.change_text(105, 100, had_before=True) == "+5"
    assert c.change_text(95, 100, had_before=True) == "-5"
    assert c.change_text(100, 100, had_before=True) == "no change"
    assert c.change_text(1500, 1000, had_before=True) == "+500"
    assert c.change_text(1000, 1500, had_before=True) == "-500"


def test_no_yesterday_is_new_and_an_unavailable_figure_has_no_change():
    assert c.change_text(10, None, had_before=False) == "new"
    assert (
        c.change_text(10, None, had_before=True) == "new"
    )  # yesterday could not be read
    assert c.change_text(None, 10, had_before=True) == ""


def test_arrows_follow_the_sign():
    assert c._arrow("+5").startswith("▲")
    assert c._arrow("-5").startswith("▼")
    assert c._arrow("no change") == "no change"


def render(today, before, before_day=BEFORE_DAY, problems=()):
    return c.render(
        DAY, today, before, before_day, {"AL": "Alabama", "AK": "Alaska"}, problems
    )


def test_the_text_shows_the_national_table_first_then_crawls_jobs_and_states():
    today = snap(governments=(10, 5, 3), with_website=(8, None, 3)) | {
        ("US", "all", "youtube_videos_added_24h"): 42,
        ("AL", "city", "governments"): 10,
    }
    before = snap(governments=(10, 5, 3), with_website=(6, 1, 3))
    report = render(
        today, before, problems=["Stalled: discover has done nothing for 2 hours"]
    )
    text = report.text
    assert (
        text.index("Cities")
        < text.index("Added by the crawls")
        < text.index("Jobs that stalled")
        < text.index("Alabama")
    )
    assert "8 (+2)" in text and "not available" in text and "3 (no change)" in text
    assert "42" in text and "Stalled: discover" in text
    assert (
        "<table" in report.html
        and "not available" in report.html
        and "▲ +2" in report.html
    )


def test_no_problem_says_none_and_no_earlier_snapshot_says_so():
    report = render(snap(governments=(1, 1, 1)), {}, before_day=None)
    assert (
        "None." in report.text
        and "no earlier snapshot yet" in report.text
        and "(new)" in report.text
    )


def test_states_are_sorted_by_name_and_a_kind_a_state_lacks_is_zero():
    today = {
        ("AL", "city", "governments"): 4,
        ("AL", "county", "governments"): 2,
        ("AK", "city", "governments"): 1,
    }
    text = render(today, {}, before_day=None).text
    assert text.index("Alabama") < text.index("Alaska")
    assert c._state_line_values(today, "AK", "governments") == "1/0/0"
    assert (
        c._state_line_values(today, "AL", "with_website") == "–/0/–"
    )  # a measure we hold no row for


def test_state_change_needs_a_snapshot_to_compare_with():
    today = {("AL", "city", "governments"): 4}
    assert c._state_change(today, {}, "AL", "governments") is None
    assert (
        c._state_change(today, {("AL", "city", "governments"): 1}, "AL", "governments")
        == 3
    )


def test_date_argument():
    assert c.parse_date("2026-12-17") == DAY
    with pytest.raises(argparse.ArgumentTypeError):
        c.parse_date("17/12/2026")


def test_a_bad_or_future_date_stops_the_command(capsys):
    with pytest.raises(SystemExit) as bad:
        c.main(["--date", "yesterday"])
    assert bad.value.code == 2
    with pytest.raises(SystemExit) as future:
        c.main(["--date", "2999-01-01", "--no-build"])
    assert future.value.code == 2


def test_the_address_comes_from_the_environment_and_a_missing_one_sends_nothing(
    monkeypatch,
):
    report = c.Report("subject", "text", "<p>html</p>")
    assert c.send(report, {}) is False
    from core_lib.email.transports import fake_outbox

    outbox = fake_outbox()
    outbox.sent.clear()
    env = {
        "COVERAGE_REPORT_TO": "owner@example.org",
        "EMAIL_TRANSPORT": "fake",
        "EMAIL_FROM": "Reports <r@example.org>",
    }
    assert c.send(report, env) is True
    assert outbox.envelopes[-1] == ("r@example.org", "owner@example.org")
    assert outbox.sent[-1]["Subject"] == "subject"
    assert outbox.sent[-1].get_body(("plain",)) is not None


def test_job_problems_names_a_failed_launch_and_ignores_a_good_one(tmp_path):
    batch = tmp_path / "batch_jobs"
    batch.mkdir()
    for name, code in (
        ("launch_good_20261217_010101", "0"),
        ("launch_bad_20261217_010101", "2"),
    ):
        (batch / f"{name}.log").write_text("x")
        (batch / f"{name}.exit").write_text(code + "\n")
    (batch / "launch_gone_20261217_010101.log").write_text("x")  # no exit file: crashed
    found = c.job_problems(tmp_path)
    assert any("Failed: bad ended with error 2" in p for p in found)
    assert any("Crashed: gone" in p for p in found)
    assert not any("good" in p for p in found)
