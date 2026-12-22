"""GET /api/legislation and /api/legislation/facets (#2893).

The DB layer is mocked: rows are test stand-ins shaped like public.legislative_item,
not warehouse figures.
"""

from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import legislation


class _Row(dict):
    pass


class _Conn:
    def __init__(self, rows=None, total=0):
        self.rows = [_Row(r) for r in (rows or [])]
        self.total = total
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return self.total

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(
        conn: _Conn, path: str, params: dict[str, Any] | None = None
    ) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(legislation, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(legislation.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


def _item(**kw) -> dict[str, Any]:
    base = dict(
        legislative_item_id="a1",
        item_type="bill",
        item_subtype="bill",
        level="state",
        identifier="HB 2012",
        title="Dental therapy",
        status="passed",
        introduced_date=date(2026, 2, 1),
        final_action_date=date(2026, 5, 2),
        jurisdiction_name="Alabama",
        state_code="AL",
        state="Alabama",
        source_url="https://example.test/hb2012",
        bill_uid="487ef513d1fe883f363eadd5bf2d238c",
        local_legislation_id=None,
    )
    base.update(kw)
    return base


def test_list_shapes_cards_and_urls(get) -> None:
    rows = [
        _item(),
        _item(
            legislative_item_id="b2",
            item_type="ordinance",
            item_subtype="rezoning",
            level="local",
            identifier="Ord 5",
            bill_uid=None,
            local_legislation_id="deadbeef" * 4,
            jurisdiction_name="Tuscaloosa",
            source_url="https://city.test/ord5",
        ),
        _item(
            legislative_item_id="c3",
            item_type="resolution",
            item_subtype="resolution",
            level="local",
            identifier="Res 9",
            bill_uid=None,
            local_legislation_id="cafebabe" * 4,
            jurisdiction_name="Tuscaloosa",
            source_url="https://city.test/res9",
        ),
    ]
    r = get(_Conn(rows=rows, total=3), "/api/legislation")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3
    first, second, third = body["items"]
    assert (
        first["url"] == "/bill/487ef513d1fe883f363eadd5bf2d238c"
    )  # state bill: the site page
    assert (
        first["introduced_date"] == "2026-02-01"
        and first["final_action_date"] == "2026-05-02"
    )
    assert second["url"] == f"/ordinances/{'deadbeef' * 4}"  # local ordinance: our details page
    assert second["source_url"] == "https://city.test/ord5"
    assert second["jurisdiction_name"] == "Tuscaloosa"
    assert third["url"] == "https://city.test/res9"  # local resolution without detail page: source fallback


def test_list_order_paging_and_defaults(get) -> None:
    conn = _Conn()
    get(conn, "/api/legislation", {"limit": 10, "offset": 20})
    sql, params = conn.calls[1]
    assert (
        "COALESCE(li.final_action_date, li.introduced_date) DESC NULLS LAST, li.identifier"
        in sql
    )
    assert params[-2:] == (10, 20)
    assert get(_Conn(), "/api/legislation", {"limit": 101}).status_code == 422
    conn2 = _Conn()
    get(conn2, "/api/legislation")
    assert conn2.calls[1][1][-2:] == (24, 0)


@pytest.mark.parametrize(
    "params",
    [
        {"type": "law"},
        {"subtype": "memo"},
        {"status": "maybe"},
        {"body": "wizard_council"},
    ],
)
def test_invalid_enum_values_are_422(get, params) -> None:
    assert get(_Conn(), "/api/legislation", params).status_code == 422
    assert (
        get(
            _Conn(),
            "/api/legislation/facets",
            {k: v for k, v in params.items() if k in ("status", "body")}
            or {"status": "maybe"},
        ).status_code
        == 422
    )


def test_filters_reach_sql(get) -> None:
    conn = _Conn()
    get(
        conn,
        "/api/legislation",
        {
            "type": "resolution",
            "subtype": "joint",
            "status": "passed",
            "state": "Alabama",
            "jurisdiction_id": "0177256",
            "q": "dental",
        },
    )
    count_sql, params = conn.calls[0]
    assert "AL" in params and "passed" in params and "0177256" in params
    assert "resolution" in params and "joint" in params and "dental" in params
    assert "plainto_tsquery('english'" in count_sql


def test_city_and_body_are_local_only_and_join_local_legislation(get) -> None:
    conn = _Conn()
    get(conn, "/api/legislation", {"city": "Tuscaloosa", "body": "planning_zoning"})
    sql, params = conn.calls[0]
    assert "li.level = 'local'" in sql
    assert "ll.body_type" in sql and "ILIKE" in sql
    assert "%Tuscaloosa%" in params and "planning_zoning" in params


def test_unscoped_count_does_not_join(get) -> None:
    conn = _Conn()
    get(conn, "/api/legislation")
    assert "JOIN" not in conn.calls[0][0]


def test_facets_group_sort_and_label(get) -> None:
    rows = [
        {"item_type": "bill", "item_subtype": "bill", "n": 100},
        {"item_type": "resolution", "item_subtype": "joint", "n": 30},
        {"item_type": "resolution", "item_subtype": "simple", "n": 50},
        {"item_type": "bill", "item_subtype": "constitutional_amendment", "n": 5},
        {"item_type": "ballot_measure", "item_subtype": "initiative", "n": 7},
        {"item_type": "resolution", "item_subtype": "resolution", "n": 2},
    ]
    r = get(_Conn(rows=rows), "/api/legislation/facets", {"state": "AL"})
    assert r.status_code == 200
    types = r.json()["types"]
    assert [t["item_type"] for t in types] == ["bill", "resolution", "ballot_measure"]
    assert types[0]["label"] == "Bills" and types[0]["count"] == 105
    res = types[1]
    assert res["label"] == "Resolutions" and res["count"] == 82
    assert [(s["item_subtype"], s["label"], s["count"]) for s in res["subtypes"]] == [
        ("simple", "Simple resolution", 50),
        ("joint", "Joint resolution", 30),
        ("resolution", "Local resolution", 2),
    ]
    assert types[2]["subtypes"][0]["label"] == "Initiative"


def test_facets_empty(get) -> None:
    assert get(_Conn(rows=[]), "/api/legislation/facets").json() == {"types": []}


def _norm(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def test_facet_counts_use_the_same_scope_as_list_totals(get) -> None:
    """A facet count is the list total for the same filters plus that type / subtype.

    Both queries are built from one scope helper, so the facet's WHERE is the list's WHERE minus the
    type/subtype predicates, with the same params in the same positions (live-checked against the DB too).
    """
    scope = {
        "status": "passed",
        "state": "AL",
        "city": "Tuscaloosa",
        "body": "council",
        "q": "zoning",
    }
    fconn = _Conn()
    get(fconn, "/api/legislation/facets", scope)
    lconn = _Conn()
    get(
        lconn, "/api/legislation", {**scope, "type": "ordinance", "subtype": "rezoning"}
    )

    f_sql, f_params = fconn.calls[0]
    l_sql, l_params = lconn.calls[0]
    f_where = _norm(f_sql).split(" WHERE ", 1)[1].split(" GROUP BY ", 1)[0]
    l_where = _norm(l_sql).split(" WHERE ", 1)[1]
    assert (
        l_where
        == f"{f_where} AND li.item_type = ${len(f_params) + 1} AND li.item_subtype = ${len(f_params) + 2}"
    )
    assert l_params == (*f_params, "ordinance", "rezoning")
    # same FROM / joins
    assert (
        _norm(f_sql).split(" WHERE ")[0].split(" FROM ")[1]
        == _norm(l_sql).split(" WHERE ")[0].split(" FROM ")[1]
    )


def test_routes_are_in_both_apps() -> None:
    from api.app import app as exported
    from api.main import app as served

    for a in (exported, served):
        paths = {getattr(r, "path", "") for r in a.routes}
        assert "/api/legislation" in paths and "/api/legislation/facets" in paths
