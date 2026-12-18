"""#4409: nonprofit search results link to a page here only when one exists. DB mocked; EINs are test stand-ins."""

from __future__ import annotations

import asyncio
from typing import Any, Self

import pytest

from api.routes import organizations as orgs


class _Conn:
    def __init__(
        self, have: set[str], table: bool = True, error: Exception | None = None
    ) -> None:
        self.have, self.table, self.error = have, table, error
        self.asked: list[Any] = []

    async def fetchval(self, sql: str, *params: Any) -> Any:
        return self.table

    async def fetch(self, sql: str, *params: Any) -> Any:
        if self.error:
            raise self.error
        self.asked.append(params[0])
        assert (
            "WHERE master_org_id = ANY" in sql
        )  # the indexed key the organization page reads by
        return [{"master_org_id": e} for e in params[0] if e in self.have]

    def acquire(self) -> Self:
        return self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def run(monkeypatch):
    def _run(conn: _Conn, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(orgs, "get_db_pool", pool)
        return asyncio.run(orgs.with_org_pages(results))

    return _run


def test_links_only_the_results_that_have_a_page(run) -> None:
    conn = _Conn({"990000001"})
    out = run(
        conn,
        [
            {"ein": "990000001", "name": "A"},
            {"ein": "99-0000002", "name": "B"},
            {"name": "C"},
        ],
    )
    assert [r["master_org_id"] for r in out] == ["990000001", None, None]
    assert out[0]["name"] == "A"
    assert conn.asked == [["990000001", "990000002"]]


def test_no_table_or_a_failure_gives_no_links_not_an_error(run) -> None:
    assert [
        r["master_org_id"]
        for r in run(_Conn({"990000001"}, table=False), [{"ein": "990000001"}])
    ] == [None]
    failed = _Conn({"990000001"}, error=RuntimeError("down"))
    assert [r["master_org_id"] for r in run(failed, [{"ein": "990000001"}])] == [None]


def test_a_value_that_is_not_an_ein_is_never_looked_up(run) -> None:
    conn = _Conn(set())
    run(conn, [{"ein": "abc"}, {"ein": "12345"}, {"ein": ""}])
    assert conn.asked == []
