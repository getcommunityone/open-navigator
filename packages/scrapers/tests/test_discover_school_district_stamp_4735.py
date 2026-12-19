"""#4735: a school district with no progress row gets one when Discover stamps it, on the table's own key."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scrapers.youtube import discover_progress as dp

SCHOOL_DISTRICTS = "bronze.bronze_jurisdictions_school_districts_scraped"
TOWNSHIPS = "bronze.bronze_jurisdictions_townships_scraped"


def _conn(rowcount: int):
    conn = MagicMock()
    cur = MagicMock()
    cur.rowcount = rowcount
    conn.cursor.return_value = cur
    return conn, cur


def _inserts(cur) -> list[str]:
    return [c.args[0] for c in cur.execute.call_args_list if "INSERT INTO" in c.args[0]]


@pytest.mark.parametrize("stamp", [dp.stamp_site_checked, dp.stamp_channel_checked])
def test_a_school_district_with_no_row_gets_one_keyed_on_geoid(monkeypatch, stamp):
    conn, cur = _conn(rowcount=0)
    monkeypatch.setattr(dp, "ensure_scraped_tables", lambda _c: None)
    # Maricopa County Regional School District, AZ: no progress row on 2026-12-19.
    assert stamp(conn, state_code="az", geoid="0403860", entity="school_districts") is True
    inserts = _inserts(cur)
    assert len(inserts) == 1
    assert f"INSERT INTO {SCHOOL_DISTRICTS}" in inserts[0]
    assert "ON CONFLICT (geoid)" in inserts[0]
    # A migration-built table generates jurisdiction_id, which takes no value, not even NULL.
    assert "jurisdiction_id" not in inserts[0]
    conn.commit.assert_called_once()


@pytest.mark.parametrize("stamp", [dp.stamp_site_checked, dp.stamp_channel_checked])
def test_a_school_district_with_a_row_is_only_updated(monkeypatch, stamp):
    conn, cur = _conn(rowcount=1)
    monkeypatch.setattr(dp, "ensure_scraped_tables", lambda _c: None)
    assert stamp(conn, state_code="AZ", geoid="0404720", entity="school_districts") is True
    assert _inserts(cur) == []


def test_townships_keep_their_two_column_key(monkeypatch):
    conn, cur = _conn(rowcount=0)
    monkeypatch.setattr(dp, "ensure_scraped_tables", lambda _c: None)
    assert dp.stamp_site_checked(conn, state_code="MI", geoid="2600100100", entity="townships") is True
    inserts = _inserts(cur)
    assert f"INSERT INTO {TOWNSHIPS}" in inserts[0]
    assert "ON CONFLICT (usps, geoid)" in inserts[0]


def test_special_districts_still_carry_their_jurisdiction_id(monkeypatch):
    conn, cur = _conn(rowcount=0)
    monkeypatch.setattr(dp, "ensure_scraped_tables", lambda _c: None)
    assert dp.stamp_channel_checked(conn, state_code="TX", geoid="48001", entity="special_districts") is True
    call = next(c for c in cur.execute.call_args_list if "INSERT INTO" in c.args[0])
    assert "jurisdiction_id" in call.args[0]
    assert call.args[1] == ("TX", "48001", "special_district_48001")
