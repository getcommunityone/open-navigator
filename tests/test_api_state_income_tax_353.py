"""GET /api/local-finance/state-income-tax applies a state's loaded brackets to the reader's income (#353).

The DB layer is mocked with a fake pool. Brackets here are synthetic round numbers used only in this test; they are not
any real state's schedule.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import state_income_tax as route


def _b(
    floor: float,
    rate: float,
    std: float | None = 1000,
    exemption: float | None = 500,
    **over: Any,
) -> dict:
    row = {
        "state_code": "AL",
        "state": "Alabama",
        "tax_year": 2026,
        "filing_status": "single",
        "bracket_floor": floor,
        "rate_pct": rate,
        "standard_deduction": std,
        "personal_exemption": exemption,
        "source": "Test source",
    }
    row.update(over)
    return row


THREE = [_b(0, 2), _b(10_000, 4), _b(50_000, 5)]


# --- the bracket math ------------------------------------------------------------------------------------------------


def test_estimate_walks_each_bracket() -> None:
    # taxable = 61,500 - 1,000 - 500 = 60,000 -> 2% of 10,000 + 4% of 40,000 + 5% of 10,000 = 200 + 1,600 + 500
    est = route.estimate_tax(61_500, THREE)
    assert est["taxable_income"] == 60_000
    assert est["estimated_tax"] == 2_300
    assert est["effective_rate_pct"] == round(2_300 / 61_500 * 100, 2)
    assert est["no_income_tax"] is False
    assert [b["bracket_floor"] for b in est["brackets"]] == [0, 10_000, 50_000]


def test_estimate_inside_the_first_bracket_and_order_does_not_matter() -> None:
    est = route.estimate_tax(6_500, list(reversed(THREE)))
    assert est["taxable_income"] == 5_000
    assert est["estimated_tax"] == 100


def test_income_below_deductions_owes_nothing() -> None:
    est = route.estimate_tax(1_200, THREE)
    assert est["taxable_income"] == 0
    assert est["estimated_tax"] == 0
    assert est["no_income_tax"] is False


def test_null_deductions_count_as_none_taken() -> None:
    est = route.estimate_tax(10_000, [_b(0, 3, std=None, exemption=None)])
    assert est["standard_deduction"] is None
    assert est["taxable_income"] == 10_000
    assert est["estimated_tax"] == 300


def test_zero_rate_state_is_no_income_tax() -> None:
    est = route.estimate_tax(80_000, [_b(0, 0, std=None, exemption=None)])
    assert est["estimated_tax"] == 0
    assert est["no_income_tax"] is True


def test_zero_income_has_zero_effective_rate() -> None:
    assert route.estimate_tax(0, THREE)["effective_rate_pct"] == 0.0


def test_no_brackets_is_an_error() -> None:
    with pytest.raises(ValueError):
        route.estimate_tax(1, [])


# --- the route -------------------------------------------------------------------------------------------------------


class _Conn:
    def __init__(self, rows: list[dict] | Exception):
        self.rows = rows
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_exc: object) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def call(monkeypatch):
    def make(rows: list[dict] | Exception, params: dict[str, Any]):
        conn = _Conn(rows)

        async def fake_pool():
            return _Pool(conn)

        monkeypatch.setattr(route, "get_db_pool", fake_pool)
        app = FastAPI()
        app.include_router(route.router)

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as c:
                return await c.get("/api/local-finance/state-income-tax", params=params)

        return asyncio.run(go()), conn

    return make


def test_route_returns_the_estimate_with_source_and_year_string(call) -> None:
    r, conn = call(THREE, {"state": "Alabama", "income": 61500})
    assert r.status_code == 200
    body = r.json()
    assert body["state_code"] == "AL"
    assert body["tax_year"] == "2026"
    assert body["filing_status"] == "single"
    assert body["household_income"] == 61_500
    assert body["estimated_tax"] == 2_300
    assert body["source"] == "Test source"
    assert body["note"].startswith("Estimate for tax year 2026: wages only")
    assert conn.calls[0][1] == ("AL", "single", None)


def test_route_passes_year_and_filing_status(call) -> None:
    rows = [_b(0, 2, filing_status="married_joint", tax_year=2025)]
    r, conn = call(
        rows,
        {
            "state": "AL",
            "income": 50000,
            "filing_status": "married_joint",
            "year": "2025",
        },
    )
    assert r.status_code == 200
    assert r.json()["tax_year"] == "2025"
    assert conn.calls[0][1] == ("AL", "married_joint", 2025)


def test_no_income_tax_state_says_so(call) -> None:
    r, _ = call(
        [_b(0, 0, std=None, exemption=None, state_code="TX", state="Texas")],
        {"state": "TX", "income": 70000},
    )
    body = r.json()
    assert body["estimated_tax"] == 0
    assert body["no_income_tax"] is True
    assert body["note"] == "No state income tax on wages in tax year 2026."


def test_no_rows_is_404(call) -> None:
    r, _ = call([], {"state": "AL", "income": 50000})
    assert r.status_code == 404
    assert "AL" in r.json()["detail"]


def test_table_not_loaded_is_404(call) -> None:
    r, _ = call(
        asyncpg.exceptions.UndefinedTableError("relation does not exist"),
        {"state": "AL", "income": 50000},
    )
    assert r.status_code == 404
    assert "aren't loaded yet" in r.json()["detail"]


def test_other_db_error_is_500(call) -> None:
    r, _ = call(RuntimeError("boom"), {"state": "AL", "income": 50000})
    assert r.status_code == 500


@pytest.mark.parametrize(
    "params",
    [
        {"state": "", "income": 1},
        {"state": "AL", "income": -1},
        {"state": "AL", "income": 1, "filing_status": "head"},
        {"state": "AL", "income": 1, "year": "26"},
        {"state": "AL"},
    ],
)
def test_bad_input_is_rejected_with_no_query(call, params) -> None:
    r, conn = call(THREE, params)
    assert r.status_code in (400, 422)
    assert conn.calls == []


def test_route_is_mounted_in_the_app() -> None:
    from api.main import app

    assert (
        app.url_path_for("get_state_income_tax")
        == "/api/local-finance/state-income-tax"
    )
