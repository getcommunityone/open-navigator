"""Offline tests for api.routes.stats DB resolution, connection lifecycle, and cache."""
from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI

from api.routes import stats as stats_mod


@pytest.fixture(autouse=True)
def _clear_stats_cache():
    with stats_mod._cache_lock:
        stats_mod.STATS_CACHE.clear()
    yield
    with stats_mod._cache_lock:
        stats_mod.STATS_CACHE.clear()


def _make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(stats_mod.router, prefix="/api")
    return app


@asynccontextmanager
async def _client(app: FastAPI):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


def test_resolve_db_url_priority_and_normalization(monkeypatch):
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(RuntimeError, match="OPEN_NAVIGATOR_DATABASE_URL"):
        stats_mod._resolve_db_url()

    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.example/nav")
    assert stats_mod._resolve_db_url() == "postgresql://u:p@db.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL", "postgres://u:p@neon.example/nav")
    assert stats_mod._resolve_db_url() == "postgresql://u:p@neon.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost/nav")
    assert stats_mod._resolve_db_url() == "postgresql://dev@localhost/nav"

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgres://primary@neon.example/nav")
    assert stats_mod._resolve_db_url() == "postgresql://primary@neon.example/nav"


class _FakeCursor:
    def __init__(self, fail_on_execute: bool = False):
        self.fail_on_execute = fail_on_execute
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.closed = True

    def execute(self, _sql: str, _params=None):
        if self.fail_on_execute:
            raise RuntimeError("boom")

    def fetchone(self):
        return (5,)

    def fetchall(self):
        return [("MA", 10)]


class _FakeConn:
    def __init__(self, fail_on_execute: bool = False):
        self.fail_on_execute = fail_on_execute
        self.closed = False
        self.rolled_back = False

    def cursor(self):
        return _FakeCursor(fail_on_execute=self.fail_on_execute)

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_db_connection_rolls_back_and_closes_on_error(monkeypatch):
    conn = _FakeConn(fail_on_execute=True)
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://test@localhost/nav")
    monkeypatch.setattr(stats_mod.psycopg2, "connect", lambda _dsn: conn)

    with pytest.raises(RuntimeError, match="boom"):
        with stats_mod._db_connection() as c, c.cursor() as cur:
            cur.execute("SELECT 1")

    assert conn.rolled_back is True
    assert conn.closed is True


def test_calculate_stats_uses_single_connection(monkeypatch):
    connect_calls = []
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://test@localhost/nav")

    def _fake_connect(dsn: str):
        c = _FakeConn()
        connect_calls.append((dsn, c))
        return c

    monkeypatch.setattr(stats_mod.psycopg2, "connect", _fake_connect)
    result = stats_mod.calculate_stats(state="MA")
    assert len(connect_calls) == 1
    assert connect_calls[0][1].closed is True
    assert result["state"] == "MA"
    assert result["jurisdictions"] == 5


def test_cache_respects_monotonic_ttl_and_max_entries(monkeypatch):
    clock = {"t": 100.0}
    monkeypatch.setattr(stats_mod.time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(stats_mod, "_MAX_CACHE_ENTRIES", 2)

    calls = {"n": 0}

    def _fake_calc(state=None, county=None, city=None):
        calls["n"] += 1
        return {"state": state, "n": calls["n"]}

    monkeypatch.setattr(stats_mod, "calculate_stats_from_db", _fake_calc)

    r1 = stats_mod.get_cached_stats(state="MA")
    r2 = stats_mod.get_cached_stats(state="MA")
    assert r1 == r2
    assert "_expires_at" not in r1
    assert calls["n"] == 1

    # Exceed max entries (2)
    stats_mod.get_cached_stats(state="TX")
    stats_mod.get_cached_stats(state="NY")
    assert "state:MA" not in stats_mod.STATS_CACHE

    # Expire remaining entries
    clock["t"] += stats_mod._CACHE_TTL_S + 1.0
    r3 = stats_mod.get_cached_stats(state="NY")
    assert r3["n"] == 4


def test_evict_state_cache_does_not_collide_prefixes():
    with stats_mod._cache_lock:
        stats_mod.STATS_CACHE["state:MA"] = {"_expires_at": 9999.0}
        stats_mod.STATS_CACHE["city:MA:Boston"] = {"_expires_at": 9999.0}
        stats_mod.STATS_CACHE["state:M"] = {"_expires_at": 9999.0}

    stats_mod._evict_state_cache("M")
    assert "state:M" not in stats_mod.STATS_CACHE
    assert "state:MA" in stats_mod.STATS_CACHE
    assert "city:MA:Boston" in stats_mod.STATS_CACHE

    stats_mod._evict_state_cache("MA")
    assert "state:MA" not in stats_mod.STATS_CACHE
    assert "city:MA:Boston" not in stats_mod.STATS_CACHE


@pytest.mark.asyncio
async def test_stats_endpoints_offload_and_redact_errors(monkeypatch):
    monkeypatch.setattr(stats_mod, "get_cached_stats", lambda **_kw: {"jurisdictions": 4})
    monkeypatch.setattr(stats_mod, "_fetch_state_breakdown", lambda: {"MA": {"meetings": 12}})

    app = _make_app()
    async with _client(app) as client:
        r1 = await client.get("/api/stats?state=MA")
        assert r1.status_code == 200
        assert r1.json()["data"] == {"jurisdictions": 4}

        r2 = await client.get("/api/stats/detailed")
        assert r2.status_code == 200
        assert r2.json()["data"]["state_breakdown"] == {"MA": {"meetings": 12}}

        r3 = await client.post("/api/stats/refresh?state=MA")
        assert r3.status_code == 200
        assert r3.json()["success"] is True

    def _boom(**_kw):
        raise RuntimeError("secret-db-password")

    monkeypatch.setattr(stats_mod, "get_cached_stats", _boom)
    async with _client(app) as client:
        r_err = await client.get("/api/stats")
    assert r_err.status_code == 500
    assert "secret-db-password" not in r_err.text


def test_get_cached_stats_failure_returns_no_invented_counts(monkeypatch):
    """#1626: a failed stats query must not yield realistic-looking constants."""

    def _boom(**_kw):
        raise RuntimeError("db down")

    monkeypatch.setattr(stats_mod, "calculate_stats_from_db", _boom)
    with pytest.raises(stats_mod.StatsUnavailableError):
        stats_mod.get_cached_stats()


@pytest.mark.asyncio
async def test_stats_endpoint_503_without_counts_on_query_failure(monkeypatch):
    def _boom(**_kw):
        raise RuntimeError("db down")

    monkeypatch.setattr(stats_mod, "calculate_stats_from_db", _boom)
    async with _client(_make_app()) as client:
        for path in ("/api/stats", "/api/stats/detailed"):
            resp = await client.get(path)
            assert resp.status_code == 503
            body = resp.text
            assert not any(ch.isdigit() for ch in body)
            assert "43,726" not in body and "925" not in body


@pytest.mark.asyncio
async def test_real_db_outage_returns_503_not_zero_counts(monkeypatch):
    """#1649 review: a failing connection (not a patched function) must give 503."""
    def _no_db(_dsn):
        raise stats_mod.psycopg2.OperationalError("could not connect to server")

    monkeypatch.setattr(stats_mod.psycopg2, "connect", _no_db)
    async with _client(_make_app()) as client:
        for path in ("/api/stats", "/api/stats?state=AL", "/api/stats?state=AL&city=Tuscaloosa"):
            resp = await client.get(path)
            assert resp.status_code == 503, path
            assert not any(ch.isdigit() for ch in resp.json().get("detail", ""))


def test_no_invented_values_remain_in_stats_source():
    from pathlib import Path

    src = Path(stats_mod.__file__).read_text()
    for literal in ("1,000s", "4,372", "County (TBD)", "School District'}", "* 0.1"):
        assert literal not in src, literal
