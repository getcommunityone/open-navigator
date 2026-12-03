"""#1630: ISO timestamp strings must reach asyncpg as datetimes, not text."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from ingestion.leagueofcities.directories import LeagueDirectoryRow
from ingestion.uscm.mayors import MayorRow

_MAYOR_BASE = {
    "source": "uscm",
    "source_version": "meet_the_mayors_us_20260510",
    "natural_key": "AL:Tuscaloosa",
    "state_code": "AL",
    "municipality_name": "Tuscaloosa",
}

_LEAGUE_BASE = {
    "source": "leagueofcities",
    "source_version": "test",
    "natural_key": "AL:tuscaloosa",
    "row_key": "AL:tuscaloosa",
    "state_code": "AL",
    "municipality_name": "Tuscaloosa",
}


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("2026-05-10T19:31:33Z", datetime(2026, 5, 10, 19, 31, 33, tzinfo=UTC)),
        (
            "2026-05-13T23:51:34.485223+00:00",
            datetime(2026, 5, 13, 23, 51, 34, 485223, tzinfo=UTC),
        ),
    ],
)
def test_mayor_row_parses_iso_scraped_at(raw, expected):
    row = MayorRow(**_MAYOR_BASE, scraped_at=raw)
    assert isinstance(row.scraped_at, datetime)
    assert row.scraped_at == expected
    assert row.scraped_at.tzinfo is not None


def test_mayor_row_scraped_at_may_be_missing():
    assert MayorRow(**_MAYOR_BASE).scraped_at is None


@pytest.mark.parametrize(
    "raw, expected",
    [
        (
            "2026-05-13T23:51:34.485223+00:00",
            datetime(2026, 5, 13, 23, 51, 34, 485223, tzinfo=UTC),
        ),
        ("2026-05-10T19:31:33Z", datetime(2026, 5, 10, 19, 31, 33, tzinfo=UTC)),
    ],
)
def test_league_row_parses_iso_extracted_at(raw, expected):
    row = LeagueDirectoryRow(**_LEAGUE_BASE, league_state_extracted_at=raw)
    assert isinstance(row.league_state_extracted_at, datetime)
    assert row.league_state_extracted_at == expected


def test_league_row_extracted_at_may_be_missing():
    assert LeagueDirectoryRow(**_LEAGUE_BASE).league_state_extracted_at is None
