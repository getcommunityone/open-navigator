"""#2378: /api/ready is 200 only when the serving database answers; /api/health never touches it (#2371)."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient


class _Conn:
    def __init__(self, fail: Exception | None = None, delay: float = 0.0) -> None:
        self.fail, self.delay = fail, delay

    async def fetchval(self, sql: str):
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise self.fail
        return 1


class _Acquire:
    def __init__(self, conn: _Conn) -> None:
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *exc) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn) -> None:
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture()
def client():
    from api.main import app

    return TestClient(app)


def _pool_returning(monkeypatch, conn: _Conn | None = None, create_error: Exception | None = None) -> None:
    from api.routes import search_postgres

    async def fake_get_db_pool():
        if create_error:
            raise create_error
        return _Pool(conn or _Conn())

    monkeypatch.setattr(search_postgres, "get_db_pool", fake_get_db_pool)


def test_ready_when_the_database_answers(client, monkeypatch) -> None:
    _pool_returning(monkeypatch)
    r = client.get("/api/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready" and r.json()["database"] == "ok"


def test_not_ready_when_the_query_fails_and_no_detail_leaks(client, monkeypatch) -> None:
    _pool_returning(monkeypatch, _Conn(fail=RuntimeError("connection to secret-host.neon.tech refused")))
    r = client.get("/api/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "not_ready" and body["database"] == "unavailable"
    assert "secret-host" not in r.text and "refused" not in r.text


def test_not_ready_when_the_pool_cannot_be_created(client, monkeypatch) -> None:
    _pool_returning(monkeypatch, create_error=ValueError("DATABASE_URL not configured"))
    r = client.get("/api/ready")
    assert r.status_code == 503
    assert "DATABASE_URL" not in r.text


def test_not_ready_on_timeout(client, monkeypatch) -> None:
    monkeypatch.setenv("READY_DB_TIMEOUT_SECONDS", "0.05")
    _pool_returning(monkeypatch, _Conn(delay=1.0))
    r = client.get("/api/ready")
    assert r.status_code == 503


def test_health_stays_liveness_only(client, monkeypatch) -> None:
    _pool_returning(monkeypatch, create_error=ValueError("down"))
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "healthy"


def test_ready_is_exempt_from_the_rate_limiter() -> None:
    import api.main as m

    assert "/api/ready" in m.rate_limit_config.exempt
