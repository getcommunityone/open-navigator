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
        for kind, value in zip(("city", "town", "county"), triple, strict=True):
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


def history_of(*snaps):
    """Earlier days, newest first."""
    return [(date(2026, 12, 16 - i), s) for i, s in enumerate(snaps)]


def render(today, history=(), problems=()):
    return c.render(
        DAY, today, list(history), {"AL": "Alabama", "AK": "Alaska"}, problems
    )


CRAWL = ("US", "all", "youtube_videos_added_24h")


def test_average_over_fewer_than_seven_days_says_how_many():
    key = ("US", "city", "with_website")
    hist = history_of({key: 100}, {key: 200}, {key: 300})
    avg, days = c.average(hist, key)
    assert (avg, days) == (200, 3)
    assert c.versus_average(250, avg, days) == "+50 (avg of 3 days)"
    assert c.average_label(1) == "avg of 1 day"
    assert c.average_label(7) == ""


def test_average_leaves_out_nulls_and_missing_days_never_counting_them_as_zero():
    key = ("US", "city", "with_website")
    hist = history_of({key: 100}, {key: None}, {}, {key: 300})
    assert c.average(hist, key) == (200, 2)
    assert c.average(history_of({key: None}), key) == (None, 0)


def test_no_history_says_so_and_new_changes():
    key = ("US", "city", "with_website")
    assert c.average([], key) == (None, 0)
    assert c.versus_average(5, None, 0) == "no history yet"
    assert c.versus_average(None, 5.0, 3) == ""
    value, change, avg = c.benchmarked({key: 5}, [], key)
    assert (value, change, avg) == ("5", "new", "no history yet")
    assert c.benchmarked({key: None}, [], key) == ("not available", "", "")


def test_the_slowdown_flag_is_below_half_the_average():
    assert c.is_slowdown(1499, 3000.0)
    assert not c.is_slowdown(1500, 3000.0)
    assert not c.is_slowdown(0, 0.0)  # nothing to fall below
    assert not c.is_slowdown(None, 3000.0)
    assert not c.is_slowdown(10, None)


def test_a_slowdown_is_named_in_plain_words_at_the_top():
    hist = history_of(*({CRAWL: 3500},) * 7)
    today = {CRAWL: 1204}
    assert c.slowdowns(today, hist) == [
        "YouTube meeting videos added: 1,204, well below the 7-day average of 3,500"
    ]
    short = c.slowdowns(today, history_of({CRAWL: 3500}, {CRAWL: 3500}))
    assert "average of the last 2 days of 3,500" in short[0]
    text = render(today, hist).text
    assert (
        text.index("Slowdowns") < text.index("Accounted for") < text.index("Counties")
    )
    assert "Slowdowns" not in render({CRAWL: 3400}, hist).text


def test_the_text_shows_the_tables_then_crawls_jobs_and_states():
    today = snap(governments=(10, 5, 3), with_website=(8, None, 3))
    today |= {CRAWL: 42, ("AL", "city", "governments"): 10}
    before = snap(governments=(10, 5, 3), with_website=(6, 1, 3))
    text = render(
        today, history_of(before), ["Stalled: discover has done nothing for 2 hours"]
    ).text
    assert (
        text.index("Cities")
        < text.index("Special districts")
        < text.index("Added by the crawls")
    )
    assert (
        text.index("Added by the crawls")
        < text.index("Jobs that stalled")
        < text.index("Alabama")
    )
    assert "not available" in text and "no change" in text and "+2" in text
    assert "Stalled: discover" in text
    assert "<table" in render(today, history_of(before)).html


def test_no_problem_says_none_and_no_earlier_snapshot_says_so():
    report = render(snap(governments=(1, 1, 1)))
    assert (
        "None." in report.text
        and "No earlier day is stored yet" in report.text
        and "no history yet" in report.text
    )


def test_accounted_for_table_totals_and_leaves_what_it_cannot_match_out():
    today = {}
    for kind, census, ours, matched, notgov in (
        ("county", 10, 11, 10, 1),
        ("school_district", 5, 4, None, 2),
    ):
        today[("US", kind, "census_governments")] = census
        today[("US", kind, "in_our_list")] = ours
        today[("US", kind, "matched_to_census")] = matched
        today[("US", kind, "not_governments")] = notgov
    rows, total = c.accounted_rows(today, {})
    by = {r[0]: r for r in rows}
    assert by["Counties"][1:] == ["10", "11", "10", "+1", "1"]
    assert by["School districts"][3] == "–"  # matched: not available
    assert (
        total[1] == "–"
    )  # three kinds have no row at all, so the total is unavailable
    assert total[3] == "–"


def test_states_are_sorted_by_name_and_a_kind_a_state_lacks_is_zero():
    today = {
        ("AL", "city", "governments"): 4,
        ("AL", "county", "governments"): 2,
        ("AK", "city", "governments"): 1,
    }
    text = render(today).text
    assert text.index("Alabama") < text.index("Alaska")
    assert c._state_line_values(today, "AK", "governments") == "0/1/0/0"
    assert c._state_line_values(today, "AL", "with_website") == "–/–/0/0"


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


def pop_snap(kind="county", den=1000, **nums):
    out = {("US", kind, "governments_pop"): den, ("US", kind, "governments"): 10}
    for m, v in nums.items():
        out[("US", kind, f"{m}_pop")] = v
        out[("US", kind, m)] = 4
    return out


def test_population_share_is_people_in_governments_with_it():
    today = pop_snap(with_meeting_page=537)
    assert c.population_share(today, "county", "with_meeting_page") == 0.537
    assert c.people_text(today, [], "county", "with_meeting_page") == "53.7%"
    assert c.count_text(today, "county", "with_meeting_page", "4") == "4 (40.0%)"


def test_null_population_is_not_available_never_zero_people():
    today = pop_snap(
        den=None, with_meeting_page=None
    )  # townships: no population loaded
    assert c.population_share(today, "county", "with_meeting_page") is None
    assert c.people_text(today, [], "county", "with_meeting_page") == "not available"
    assert c.people_text(today, [], "county", "governments") == "not available"
    assert c.population_share(pop_snap(with_video=None), "county", "with_video") is None
    assert c.population_share({}, "county", "with_video") is None


def test_a_zero_denominator_is_not_available():
    today = pop_snap(den=0, with_meeting_page=0)
    assert c.population_share(today, "county", "with_meeting_page") is None
    assert c.people_text(today, [], "county", "governments") == "not available"


def test_share_change_is_in_points_since_the_prior_day():
    today = pop_snap(with_video=300)
    before = pop_snap(with_video=250)
    assert (
        c.people_text(today, [(BEFORE_DAY, before)], "county", "with_video")
        == "30.0% (+5.0 pts)"
    )
    assert (
        c.people_text(today, [(BEFORE_DAY, today)], "county", "with_video")
        == "30.0% (same)"
    )


def test_the_email_says_the_rows_overlap_and_leads_with_people():
    text = render(pop_snap(with_video=300)).text
    assert "so these rows overlap and are not added up." in text
    assert text.index("People") < text.index("Governments", text.index("People"))


def test_documents_and_bodies_tables_lead_with_people_and_leave_gaps_unavailable():
    today = pop_snap(with_agenda=250, with_governing_body=None)
    today[("US", "county", "with_current_members")] = None
    text = render(today).text
    assert (
        text.index("Documents")
        < text.index("Leaders and bodies")
        < text.index("Local officials (people")
    )
    docs = text[text.index("Documents") : text.index("Leaders and bodies")]
    assert "With an agenda on record" in docs and "25.0%" in docs
    bodies = text[
        text.index("Leaders and bodies") : text.index("Local officials (people")
    ]
    assert "not available" in bodies


def test_leaders_block_shows_the_unlinked_count_plainly():
    today = {
        ("US", "all", "officials_local"): 1000,
        ("US", "all", "officials_linked_to_government"): 10,
        ("US", "all", "officials_not_linked_to_government"): 990,
    }
    text = render(today).text
    assert "Not linked to a government" in text and "990 (99.0%)" in text
    assert "state legislature's committee rows" in text
    assert c.LEADER_MEASURES[0][0] == "officials_local"


def test_a_missing_leaders_figure_says_not_available():
    text = render({("US", "all", "officials_local"): 5}).text
    assert "With a photo" in text and "not available" in text


NEW = ("with_mayor", "with_council_members", "with_speaker_labels", "with_topics", "with_decisions", "with_policy_frames")


def section(text, kind):
    """One kind's lines: from its heading to the blank line after it."""
    return next(b for b in text.split("\n\n") if b.startswith(c.KIND_LABELS[kind]))


@pytest.mark.parametrize("kind", c.COVERAGE_KINDS)
def test_each_section_has_people_number_and_share_for_the_new_measures_6014(kind):
    today = pop_snap(kind, **{m: 250 for m in NEW})
    today[("US", kind, "governments")] = 50
    today.update({("US", kind, m): 5 for m in NEW})
    before = {**today, ("US", kind, "with_topics"): 3}
    short = section(c.summary_text(DAY, today, [(BEFORE_DAY, before)]), kind)
    assert "With topics tagged: 25.0% of people (5 governments, 10.0%), +2" in short
    assert "With decisions on record: 25.0% of people (5 governments, 10.0%)\n" in short
    for label in ("With speakers told apart", "With frame analysis", c.SEAT_LABELS.get(kind, "With council members listed")):
        assert f"{label}: 25.0% of people (5 governments, 10.0%)" in short
        assert label in section(render(today).text, kind)
    # a county and a school district have no mayor: no line, rather than a 0
    assert ("mayor" in short) == ("mayor" in section(render(today).text, kind)) == (kind in ("city", "town"))


def test_the_short_form_never_turns_an_unread_figure_into_zero_6014():
    today = pop_snap("city", with_topics=None)
    today[("US", "city", "governments")] = 50
    today[("US", "city", "with_topics")] = None
    today[("US", "city", "with_mayor")] = 5
    text = c.summary_text(DAY, today, [])
    assert "With topics tagged: not available" in text
    assert "With a mayor listed: people not available (5 governments, 10.0%), new" in text
    assert "No earlier day is stored yet." in text

