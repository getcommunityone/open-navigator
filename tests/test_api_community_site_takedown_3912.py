"""#3912 (c): a takedown request hides a hosted community page at once. Fake pool, no database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_api_community_sites_2754 import PLACES, Conn
from test_api_governing_bodies import FakePool

import api.routes.community_sites as cs


class TakedownConn(Conn):
    """Adds an in-memory community_site_takedown table (one hidden row per jurisdiction)."""

    def __init__(self) -> None:
        super().__init__()
        self.hidden: dict[str, str] = {}
        self.ddl: list[str] = []

    async def execute(self, sql, *args):
        self.ddl.append(sql)
        return "OK"

    async def fetchrow(self, sql, *args):
        if "INSERT INTO public.community_site_takedown" in sql:
            jid, reason = args
            if jid in self.hidden:
                return None
            self.hidden[jid] = reason
            return {"takedown_id": len(self.hidden), "requested_at": datetime(2026, 12, 16, tzinfo=UTC)}
        if "FROM public.community_site_takedown" in sql:
            return {"?column?": 1} if args[0] in self.hidden else None
        if sql.strip().startswith("SELECT j.jurisdiction_id FROM"):
            return {"jurisdiction_id": args[0]} if args[0] in PLACES else None
        return await super().fetchrow(sql, *args)


@pytest.fixture()
def conn(monkeypatch):
    monkeypatch.setattr(cs, "_takedown_table_ready", False)
    monkeypatch.setattr(cs, "_takedown_limiter", cs.RateLimiter(cs.RateLimitConfig()))
    c = TakedownConn()

    async def pool():
        return FakePool(c)

    monkeypatch.setattr(cs, "get_db_pool", pool)
    return c


@pytest.fixture()
def client(conn):
    app = FastAPI()
    app.include_router(cs.router, prefix="/api")
    return TestClient(app)


def test_takedown_hides_the_page_at_once(client, conn):
    assert client.get("/api/community-sites/town_5100003").status_code == 200
    r = client.post("/api/community-sites/town_5100003/takedown", json={"reason": "Please remove this page."})
    assert r.status_code == 200
    assert r.json()["hidden"] is True and r.json()["already_hidden"] is False
    gone = client.get("/api/community-sites/town_5100003")
    assert gone.status_code == 410
    assert gone.json() == {"detail": {"hidden": True, "message": "This community page was taken down at a request."}}
    assert "place" not in gone.text and "Smallton" not in gone.text
    assert any("PRIMARY KEY" in d for d in conn.ddl)
    # public.jurisdictions is a view in the default serving mode, so no FK can point at it (#3912).
    assert not any("REFERENCES" in d for d in conn.ddl)


def test_second_request_is_idempotent(client, conn):
    first = client.post("/api/community-sites/town_5100003/takedown", json={"reason": "first"})
    second = client.post("/api/community-sites/town_5100003/takedown", json={"reason": "second"})
    assert second.status_code == 200 and second.json()["already_hidden"] is True
    assert first.json()["already_hidden"] is False
    assert conn.hidden == {"town_5100003": "first"}


def test_a_script_cannot_hide_every_page(client, conn):
    """No sign-in is needed, so one address gets three at once, then a 429 that says where to write."""
    url = "/api/community-sites/town_5100003/takedown"
    codes = [client.post(url, json={"reason": "x"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    over = client.post("/api/community-sites/cdp_5100001/takedown", json={"reason": "x"})
    assert over.status_code == 429 and "contact page" in over.json()["detail"] and int(over.headers["Retry-After"]) > 0
    assert "cdp_5100001" not in conn.hidden


def test_many_addresses_together_have_a_limit_too(client, monkeypatch):
    ips = iter(f"203.0.113.{i}" for i in range(50))
    monkeypatch.setattr(cs, "resolve_client_ip", lambda scope, proxies: next(ips))
    url = "/api/community-sites/town_5100003/takedown"
    codes = [client.post(url, json={"reason": "x"}).status_code for _ in range(25)]
    assert codes.count(200) == 20 and codes[-1] == 429


def test_unknown_jurisdiction_is_404_and_stores_nothing(client, conn):
    r = client.post("/api/community-sites/nowhere_1/takedown", json={"reason": "x"})
    assert r.status_code == 404
    assert conn.hidden == {}


def test_other_pages_are_unaffected(client):
    client.post("/api/community-sites/town_5100003/takedown", json={"reason": "x"})
    assert client.get("/api/community-sites/cdp_5100001").status_code == 200
    assert client.get("/api/community-sites/town_5100003").status_code == 410


def test_reason_is_required_and_bounded(client, conn):
    assert client.post("/api/community-sites/town_5100003/takedown", json={"reason": "  "}).status_code == 422
    assert client.post("/api/community-sites/town_5100003/takedown", json={}).status_code == 422
    assert client.post("/api/community-sites/town_5100003/takedown", json={"reason": "x" * 501}).status_code == 422
    assert conn.hidden == {}


def test_list_sql_leaves_out_hidden_pages():
    assert "community_site_takedown" in cs._LIST_SQL and "status = 'hidden'" in cs._LIST_SQL


def test_reason_is_never_logged(client, caplog):
    from loguru import logger

    msgs: list[str] = []
    sink = logger.add(lambda m: msgs.append(str(m)))
    try:
        client.post("/api/community-sites/town_5100003/takedown", json={"reason": "SECRET-REASON-TEXT"})
    finally:
        logger.remove(sink)
    assert not any("SECRET-REASON-TEXT" in m for m in msgs)
