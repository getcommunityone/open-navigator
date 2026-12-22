"""The coverage email's metro view (#4468): shares of metro areas and of their people, never a made-up 0."""

from __future__ import annotations

from datetime import date

from core_lib import coverage_report as c

DAY = date(2026, 12, 18)


def metro_snap(overrides=None):
    base = {
        ("US", "metro", "metros"): 393,
        ("US", "metro", "metros_principal_city_meeting_page"): 238,
        ("US", "metro", "metros_principal_city_video"): 193,
        ("US", "metro", "metros_central_county_meeting_page"): 246,
        ("US", "metro", "metro_population"): 288_000_000,
        ("US", "metro", "metro_population_covered"): 197_000_000,
        ("US", "outside_metro", "counties"): 1946,
        ("US", "outside_metro", "counties_meeting_page"): 648,
        ("US", "outside_metro", "population"): 45_600_000,
        ("US", "outside_metro", "population_covered"): 19_200_000,
    }
    base.update(overrides or {})
    return base


def test_metro_rows_give_the_share_of_metro_areas():
    rows, people = c.metro_lines(metro_snap(), [])
    labels = [r[0] for r in rows]
    assert labels[0] == "Metro areas" and rows[0][1] == "393"
    city = rows[labels.index("Principal city with a meeting page")]
    assert city[1] == "238 (60.6%)"
    assert (
        people[0]
        == "People covered in metro areas: 197.0 million of 288.0 million (68.4%)"
    )
    assert people[1] == (
        "Outside metro areas: 648 of 1,946 counties have a meeting page; 19.2 million of their 45.6 million people (42.1%)"
    )


def test_an_unknown_population_says_not_available_never_zero():
    _, people = c.metro_lines(
        metro_snap({("US", "metro", "metro_population_covered"): None}), []
    )
    assert people[0] == "People covered in metro areas: not available"
    _, people = c.metro_lines(
        metro_snap({("US", "outside_metro", "population"): None}), []
    )
    assert people[1] == "Outside metro areas: 648 of 1,946 counties have a meeting page"


def test_the_email_lists_the_largest_metro_areas_without_a_meeting_page():
    report = c.render(
        DAY,
        metro_snap(),
        [],
        {},
        (),
        [("Los Angeles-Long Beach-Anaheim, CA", 13_111_917)],
    )
    assert "Metro areas" in report.text
    assert "Los Angeles-Long Beach-Anaheim, CA (13.1 million)" in report.text
    assert "<h3>Metro areas</h3>" in report.html
    assert c.METRO_NOTE in report.text


def test_no_metro_rows_means_no_metro_section():
    report = c.render(DAY, {("US", "all", "officials_local"): 5}, [], {}, ())
    assert "Metro areas" not in report.text
    assert "<h3>Metro areas</h3>" not in report.html
