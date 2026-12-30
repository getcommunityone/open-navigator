"""Tests for CivicClerk cancellation flags and dbt exclusion rules (#5293)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from scrapers.platforms.public_portals import meetings_from_civicclerk

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("event_patch", "expected_canceled"),
    [
        ({"isCanceled": True}, True),
        ({"isCancelled": True}, True),
        ({"is_canceled": True}, True),
        ({"status": "Cancelled"}, True),
        ({"status": "canceled"}, True),
        ({"eventName": "City Council Meeting - CANCELLED"}, True),
        ({"eventName": "Planning Board", "eventNotice": "CANCELLED due to holiday."}, True),
        ({"eventName": "Planning Board", "eventNotice": "Meeting may be canceled due to weather."}, False),
        ({"isCanceled": "false"}, False),
        ({"status": "Active"}, False),
        ({"eventName": "City Council Meeting", "eventNotice": None}, False),
    ],
)
def test_civicclerk_carries_cancellation_flag_into_raw(event_patch: dict, expected_canceled: bool) -> None:
    event = {
        "id": 533,
        "eventName": "City Council Meeting",
        "startDateTime": "2026-12-22T18:00:00Z",
        "isDeleted": False,
        **event_patch,
    }
    (meeting,) = meetings_from_civicclerk(
        [event],
        tenant="tuscaloosaal",
        since=date(2026, 12, 1),
        jurisdiction_id="tuscaloosa_0177256",
        state_code="AL",
    )
    assert meeting.raw.get("isCanceled") is expected_canceled


def test_dbt_models_exclude_cancelled_and_empty_past_meetings() -> None:
    stg = (REPO_ROOT / "dbt_project/models/staging/stg_bronze_platform_meeting.sql").read_text(encoding="utf-8")
    assert "as is_canceled" in stg
    assert "isCanceled" in stg
    assert "cancell?ed" in stg

    upcoming = (REPO_ROOT / "dbt_project/models/marts/upcoming_meeting.sql").read_text(encoding="utf-8")
    assert "stg_bronze_platform_meeting" in upcoming
    assert "is_canceled" in upcoming
    assert "canceled_meeting_title_regex()" in upcoming

    place_pm = (REPO_ROOT / "dbt_project/models/marts/place_platform_meeting.sql").read_text(encoding="utf-8")
    assert "stg_bronze_platform_meeting" in place_pm
    assert "is_canceled" in place_pm
    assert "canceled_meeting_title_regex()" in place_pm
    # Empty past events (no agenda, minutes, or video) must remain excluded.
    assert "agenda_url is not null or minutes_url is not null or video_url is not null" in place_pm
