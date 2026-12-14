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


@pytest.fixture(autouse=True)
def _no_recorded_queries():
    """Each test starts with no recorded query outcome, so the probe path runs unless a test records one (#3539)."""
    from api import db_activity

    db_activity.reset()
    yield
    db_activity.reset()


@pytest.fixture()
def client():
    from api.main import app

    return TestClient(app)


def _pool_returning(
    monkeypatch, conn: _Conn | None = None, create_error: Exception | None = None
) -> None:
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


def test_not_ready_when_the_query_fails_and_no_detail_leaks(
    client, monkeypatch
) -> None:
    _pool_returning(
        monkeypatch,
        _Conn(fail=RuntimeError("connection to secret-host.neon.tech refused")),
    )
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


# --- #3539: a recent real query answers readiness without opening a connection ---


class _Record:
    """Stands in for asyncpg's LoggedQuery: only `exception` is read."""

    def __init__(self, exception: BaseException | None = None) -> None:
        self.exception = exception


def _pool_that_must_not_be_used(monkeypatch) -> list[str]:
    calls: list[str] = []
    from api.routes import search_postgres

    async def fake_get_db_pool():
        calls.append("get_db_pool")
        raise AssertionError(
            "readiness opened a connection although a real query just succeeded"
        )

    monkeypatch.setattr(search_postgres, "get_db_pool", fake_get_db_pool)
    return calls


def test_ready_skips_the_probe_after_a_recent_real_query(client, monkeypatch) -> None:
    from api import db_activity

    calls = _pool_that_must_not_be_used(monkeypatch)
    db_activity.note_query(
        _Record()
    )  # what the serving pool's query logger records after a query
    r = client.get("/api/ready")
    assert r.status_code == 200
    assert set(r.json()) == {"status", "database", "timestamp"}
    assert r.json()["status"] == "ready" and r.json()["database"] == "ok"
    assert calls == []


def test_ready_probes_when_the_last_success_is_older_than_the_window(
    client, monkeypatch
) -> None:
    import time

    from api import db_activity

    db_activity.mark_ok(now=time.monotonic() - 61)
    conn = _Conn(fail=RuntimeError("down"))
    _pool_returning(monkeypatch, conn)
    r = client.get("/api/ready")
    assert r.status_code == 503


def test_ready_probes_when_a_connection_failure_came_after_the_success(
    client, monkeypatch
) -> None:
    from api import db_activity

    db_activity.note_query(_Record())
    db_activity.note_query(_Record(ConnectionRefusedError("refused")))
    _pool_returning(monkeypatch, _Conn(fail=RuntimeError("down")))
    r = client.get("/api/ready")
    assert r.status_code == 503


def test_a_failed_query_that_is_not_a_connection_error_does_not_count_as_success(
    client, monkeypatch
) -> None:
    from api import db_activity

    db_activity.note_query(_Record(ValueError("bad SQL")))
    assert db_activity.recently_ok(60) is False
    _pool_returning(monkeypatch)
    r = client.get("/api/ready")
    assert r.status_code == 200


def test_a_successful_probe_answers_the_next_poll(client, monkeypatch) -> None:
    _pool_returning(monkeypatch)
    assert client.get("/api/ready").status_code == 200
    calls = _pool_that_must_not_be_used(monkeypatch)
    assert client.get("/api/ready").status_code == 200
    assert calls == []


def test_window_zero_always_probes(client, monkeypatch) -> None:
    from api import db_activity

    monkeypatch.setenv("READY_RECENT_QUERY_SECONDS", "0")
    db_activity.note_query(_Record())
    _pool_returning(monkeypatch, _Conn(fail=RuntimeError("down")))
    assert client.get("/api/ready").status_code == 503


def test_the_serving_pool_attaches_the_query_logger() -> None:
    from api import db_activity

    attached: list = []

    class _FakeConn:
        def add_query_logger(self, cb) -> None:
            attached.append(cb)

    asyncio.run(db_activity.init_connection(_FakeConn()))
    assert attached == [db_activity.note_query]
