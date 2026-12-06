"""#2038: the Public vs. Voting Officials divergence rule (SQL in api/topic_readings.py) and its endpoint.

The rule runs in Postgres, so the rule tests feed `divergence_sql` stand-in summary rows through a VALUES source
(read-only SELECT; skipped when no warehouse DSN is set). The rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import topic_readings as tr
from api.routes import topics

P1 = "bike-lanes.p1-add-lane"
DSN = os.environ.get("OPEN_NAVIGATOR_DATABASE_URL") or os.environ.get("TEST_READONLY_DSN")


def _src(rows: list[tuple]) -> str:
    """rows: (area_id, axis, for, against, neutral, publishable, validated)."""
    values = ", ".join(
        f"('state', '{a}', '{a}', '{axis}', {f}, {g}, {n}, {f + g + n}, {str(pub).lower()}, {str(val).lower()})"
        for a, axis, f, g, n, pub, val in rows
    )
    return (
        "SELECT * FROM (VALUES " + values + ") AS t(area_level, area_id, area_name, axis, for_m, against_m, neutral_m, meetings, "
        "publishable, validation_passed)"
    )


def _run(rows: list[tuple], include: bool = False) -> dict[str, Any]:
    import asyncpg

    async def go():
        conn = await asyncpg.connect(DSN)
        try:
            out = await conn.fetch(tr.divergence_sql(_src(rows), include_param=str(include).lower()))
            return {r["area_id"]: dict(r) for r in out}
        finally:
            await conn.close()

    return asyncio.run(go())


needs_db = pytest.mark.skipif(not DSN, reason="no read-only warehouse DSN")
PUB, OFF = "public_presence", "officials"


def _pair(area, pub, off, pub_ok=True, off_ok=True):
    return [(area, PUB, *pub, pub_ok, True), (area, OFF, *off, off_ok, off_ok)]


@needs_db
def test_opposite_majorities_diverge_and_carry_real_percentages():
    out = _run(_pair("AA", (2, 9, 0), (5, 2, 0)))  # public 9/11 against = 82%, officials 5/7 for = 71%
    a = out["AA"]
    assert a["divergence"] is True and a["divergence_reason"] == "divergent"
    assert (a["pub_majority"], a["pub_pct"], a["off_majority"], a["off_pct"]) == ("against", 82, "for", 71)


@needs_db
def test_same_side_no_majority_and_few_positions_do_not_diverge():
    out = _run(
        _pair("SS", (1, 8, 0), (1, 6, 0))
        + _pair("TI", (5, 5, 0), (6, 1, 0))  # public tied: no majority
        + _pair("FW", (0, 4, 0), (6, 1, 0))  # public has 4 < 5 positions
    )
    assert (out["SS"]["divergence"], out["SS"]["divergence_reason"]) == (False, "same_side")
    assert out["TI"]["divergence_reason"] == "public_no_majority" and not out["TI"]["divergence"]
    assert out["FW"]["divergence_reason"] == "public_few_positions" and not out["FW"]["divergence"]


@needs_db
def test_not_validated_officials_never_highlight():
    out = _run(_pair("NV", (1, 9, 0), (8, 1, 0), off_ok=False))
    assert out["NV"]["divergence"] is False and out["NV"]["divergence_reason"] == "officials_not_validated"
    out = _run(_pair("PN", (1, 9, 0), (8, 1, 0), pub_ok=False))
    assert out["PN"]["divergence"] is False and out["PN"]["divergence_reason"] == "public_not_publishable"


@needs_db
def test_neutral_exclude_vs_include_changes_the_base():
    rows = _pair("NE", (2, 4, 6), (6, 1, 0))  # public: 4 of 6 against excluding neutral; 4 of 12 including it
    ex = _run(rows, include=False)["NE"]
    inc = _run(rows, include=True)["NE"]
    assert ex["divergence"] is True and ex["pub_positioned"] == 6 and ex["pub_pct"] == 67
    assert inc["divergence"] is False and inc["pub_positioned"] == 12 and inc["divergence_reason"] == "public_no_majority"


def test_sql_is_scoped_to_one_proposition_and_both_axes():
    assert "a.proposition_slug = $4" in tr.DIVERGENCE_SRC_SQL
    assert "'public_presence', 'officials'" in tr.DIVERGENCE_SRC_SQL
    assert "a.topic_id = $1" in tr.DIVERGENCE_SRC_SQL


# --- endpoint assembly -----------------------------------------------------------------------------------------


def _row(area, div, reason, off_validated):
    return {
        "area_level": "state", "area_id": area, "area_name": area, "meetings": 38,
        "pub_for": 2, "pub_against": 9, "pub_neutral": 0, "pub_positioned": 11, "pub_majority": "against", "pub_pct": 82, "pub_publishable": True,
        "off_for": 5, "off_against": 2, "off_neutral": 0, "off_positioned": 7, "off_majority": "for", "off_pct": 71, "off_publishable": off_validated,
        "off_validated": off_validated, "divergence": div, "divergence_reason": reason,
    }


class _Conn:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if "SELECT DISTINCT proposition_slug" in sql:
            return [{"proposition_slug": P1}]
        return self.rows


class _Acq:
    def __init__(self, c): self.c = c
    async def __aenter__(self): return self.c
    async def __aexit__(self, *_): return None


class _Pool:
    def __init__(self, c): self.c = c
    def acquire(self): return _Acq(self.c)


def _get(monkeypatch, rows, params):
    conn = _Conn(rows)

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(topics, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/topics/100099/divergence", params=params)

    return asyncio.run(go()), conn


def test_endpoint_returns_real_percentages_and_flags(monkeypatch):
    resp, conn = _get(monkeypatch, [_row("AA", True, "divergent", True), _row("BB", False, "officials_not_validated", False)], {})
    body = resp.json()
    assert resp.status_code == 200 and body["proposition"] == P1 and body["neutral"] == "exclude" and body["available"] is True
    aa, bb = body["areas"]
    assert aa["divergence"] is True and aa["public"]["majority_pct"] == 82 and aa["officials"]["majority"] == "for" and aa["meetings"] == 38
    assert bb["divergence"] is False and bb["divergence_reason"] == "officials_not_validated"
    assert body["officials_validated"] is True  # any area validated
    sql, params = next(c for c in conn.calls if "per_axis" in c[0])
    assert params[2] == ["state"] and params[3] == P1 and params[4] is False


def test_state_scope_asks_for_counties_and_neutral_include(monkeypatch):
    _, conn = _get(monkeypatch, [], {"state": "va", "neutral": "include"})
    _, params = next(c for c in conn.calls if "per_axis" in c[0])
    assert params[1] == "VA" and params[2] == ["county", "state"] and params[4] is True


def test_nothing_validated_means_officials_validated_false(monkeypatch):
    resp, _ = _get(monkeypatch, [_row("AA", False, "officials_not_validated", False)], {})
    assert resp.json()["officials_validated"] is False


def test_bad_neutral_is_422(monkeypatch):
    resp, _ = _get(monkeypatch, [], {"neutral": "maybe"})
    assert resp.status_code == 422
