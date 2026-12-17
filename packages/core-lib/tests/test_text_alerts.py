"""#3783: the text alert job's pure parts (core_lib.notify.text_alerts). Offline; the job on Postgres is
tests/db/test_text_alerts_db_3783.py."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from core_lib.notify import text_alerts
from core_lib.notify.text_alerts import (
    TextRunCounts,
    compose_text,
    in_window,
    local_day,
    place_zones,
    plain,
)
from core_lib.notify.topic_alerts import AlertItem
from core_lib.sms import OutgoingText, segment_count


def _item(**over) -> AlertItem:
    fields = {
        "match_id": 1,
        "topic_upcoming_id": "u1",
        "item_date": date(2026, 12, 16),
        "title": "Regular meeting",
        "url": "https://agenda.example.test/1",
        "where": "Testville, AL",
        "time": "6:00 PM",
    }
    fields.update(over)
    return AlertItem(**fields)


def test_a_text_is_one_segment_with_the_link_and_how_to_stop() -> None:
    body = compose_text("Data centers", _item(), 2)
    assert body == (
        "CommunityOne Navigator, Data centers: Regular meeting, Testville, AL, Dec 16 6:00 PM. "
        "https://agenda.example.test/1 +2 more. Reply STOP to end"
    )
    assert segment_count(body) == 1
    OutgoingText(to="+12055550100", body=body)  # passes the sender's own checks


def test_a_long_title_is_shortened_and_the_time_dropped_first() -> None:
    body = compose_text(
        "Data centers",
        _item(title="Public hearing on " + "the proposed rezoning " * 8),
        0,
    )
    assert body is not None and segment_count(body) == 1 and len(body) <= 160
    assert "6:00 PM" not in body and "..." in body
    assert body.endswith("https://agenda.example.test/1 Reply STOP to end")


def test_a_long_link_drops_the_title_and_a_huge_one_is_not_texted() -> None:
    long_url = "https://agenda.example.test/" + "a" * 90
    body = compose_text("Data centers", _item(url=long_url), 0)
    assert body is not None and long_url in body and "Regular meeting" not in body
    assert (
        compose_text(
            "Data centers", _item(url="https://agenda.example.test/" + "a" * 500), 0
        )
        is None
    )


def test_curly_quotes_and_accents_never_force_a_short_segment() -> None:
    assert plain("Café “Hearing” – Año 2027 ☃") == 'Cafe "Hearing" - Ano 2027'
    body = compose_text("Zoning", _item(title="Café “Hearing”", where="Peñasco, NM"), 0)
    assert body is not None and segment_count(body) == 1 and "Penasco" in body


def test_zones_come_from_the_state_or_cover_every_zone_it_could_be() -> None:
    assert place_zones("AL") == ("America/Chicago",)
    assert place_zones("TX") == text_alerts.UNKNOWN_ZONES
    assert place_zones(None) == text_alerts.UNKNOWN_ZONES
    assert place_zones("ak") == text_alerts.ALASKA_ZONES


@pytest.mark.parametrize(
    ("hour_utc", "state", "expected"),
    [
        (14, "AL", False),  # 8:00 Central
        (15, "AL", True),  # 9:00
        (1, "AL", True),  # 19:00 the day before
        (2, "AL", False),  # 20:00
        (16, "TX", False),  # 8:00 on the Pacific side
        (17, "TX", True),  # 12:00 Eastern, 9:00 Pacific
        (1, "TX", False),  # 20:00 Eastern
    ],
)
def test_the_nine_to_eight_window(hour_utc: int, state: str, expected: bool) -> None:
    now = datetime(2026, 12, 14, hour_utc, 0, tzinfo=UTC)
    assert in_window(now, place_zones(state)) is expected


def test_the_day_is_the_places_date() -> None:
    # 01:00 UTC on the 15th is 19:00 on the 14th in Alabama.
    assert local_day(
        datetime(2026, 12, 15, 1, 0, tzinfo=UTC), place_zones("AL")
    ) == date(2026, 12, 14)


def test_the_summary_holds_counts_only() -> None:
    counts = TextRunCounts(
        readers=3, to_send=2, sent=1, left_out=1, segments=1, limit=5, sent_this_month=4
    )
    line = counts.summary(datetime(2026, 12, 14, 16, 0, tzinfo=UTC), dry_run=False)
    assert "1 sent (1 segments)" in line and "1 left out by the monthly limit" in line
    assert "4 of 5 sent this month" in line
    assert "+1" not in line and "@" not in line
    dry = TextRunCounts(to_send=2, left_out=2).summary(
        datetime(2026, 12, 14, tzinfo=UTC), dry_run=True
    )
    assert (
        "dry run" in dry
        and "TEXT_MONTHLY_LIMIT unset" in dry
        and "0 would get a text" in dry
    )


def test_the_cli_checks_its_arguments() -> None:
    with pytest.raises(SystemExit):
        text_alerts.main(["--send", "--dry-run"])
    with pytest.raises(SystemExit):
        text_alerts.main(["--only-user", "0"])
