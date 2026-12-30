"""Tests for nullable geoid on GET /api/decision/map (#1158)."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from api.routes import decisions


class _FakeConn:
    def __init__(self, rows):
        self._rows = rows

    async def fetch(self, sql, *params):
        assert "event_meeting_jurisdiction" in sql
        assert "emj.geoid" in sql
        return self._rows


class _Acquire:
    def __init__(self, conn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, *args):
        return False


class _FakePool:
    def __init__(self, rows):
        self._conn = _FakeConn(rows)

    def acquire(self):
        return _Acquire(self._conn)


def _row(**overrides):
    base = {
        "event_decision_id": "dec_1",
        "decision_id": None,
        "place_id": "place_1",
        "latitude": 33.2098,
        "longitude": -87.5692,
        "headline": "Testville council approved a test zoning item",
        "primary_theme": "Zoning and Land Use",
        "outcome": "approved",
        "vote_tally": None,
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "geoid": "0177256",
        "event_date": "2026-11-10",
        "normalized_address": "100 Main St, Testville, AL",
        "location_is_approximate": False,
        "area_name": None,
        "is_primary": True,
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize(
    "geoid",
    ["0177256", "01125", None],
)
def test_decision_map_returns_geoid_and_null(monkeypatch, geoid):
    fake_pool = _FakePool([_row(geoid=geoid)])
    monkeypatch.setattr(decisions, "get_db_pool", AsyncMock(return_value=fake_pool))
    monkeypatch.setattr(decisions, "redact_response", AsyncMock(side_effect=lambda payload, _fields: payload))

    resp = asyncio.run(decisions.get_decision_map(state="AL", bbox=None, theme=None, limit=100))

    assert resp.total == 1
    assert len(resp.pins) == 1
    assert resp.pins[0].geoid == geoid
