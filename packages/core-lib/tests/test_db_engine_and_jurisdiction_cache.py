"""Offline tests for core_lib.db.engine URL resolution and jurisdiction_id bronze cache."""
from __future__ import annotations

import sys
import types

import pytest

from core_lib.db import engine as engine_mod
from core_lib.jurisdictions import jurisdiction_id as jid_mod


@pytest.fixture(autouse=True)
def _reset_cache():
    jid_mod.clear_bronze_jurisdiction_cache()
    yield
    jid_mod.clear_bronze_jurisdiction_cache()


def _clear_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)


def test_engine_resolve_database_url_priority_and_normalization(monkeypatch: pytest.MonkeyPatch):
    _clear_db_env(monkeypatch)
    assert engine_mod._resolve_database_url() == "sqlite:///./data/users.db"

    monkeypatch.setenv("DATABASE_URL", "  postgres://u:p@db.example/nav  ")
    assert engine_mod._resolve_database_url() == "postgresql://u:p@db.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL", "postgres://u:p@neon.example/nav")
    assert engine_mod._resolve_database_url() == "postgresql://u:p@neon.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost/nav")
    assert engine_mod._resolve_database_url() == "postgresql://dev@localhost/nav"

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "  postgres://override@neon.example/nav  ")
    assert engine_mod._resolve_database_url() == "postgresql://override@neon.example/nav"


def test_jurisdiction_id_resolve_bronze_database_url(monkeypatch: pytest.MonkeyPatch):
    _clear_db_env(monkeypatch)
    assert jid_mod._resolve_bronze_database_url(None) == ""

    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.example/nav")
    assert jid_mod._resolve_bronze_database_url(None) == "postgresql://u:p@db.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL", "postgres://u:p@neon.example/nav")
    assert jid_mod._resolve_bronze_database_url(None) == "postgresql://u:p@neon.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost/nav")
    assert jid_mod._resolve_bronze_database_url(None) == "postgresql://dev@localhost/nav"

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgres://primary@neon.example/nav")
    assert jid_mod._resolve_bronze_database_url(None) == "postgresql://primary@neon.example/nav"

    assert (
        jid_mod._resolve_bronze_database_url("postgres://explicit@host/db")
        == "postgresql://explicit@host/db"
    )


class _FakeCursor:
    def __init__(self, row, *, error: Exception | None = None):
        self._row = row
        self._error = error

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, _sql, _params):
        if self._error is not None:
            raise self._error

    def fetchone(self):
        return self._row


class _FakeConn:
    def __init__(self, row, *, error: Exception | None = None):
        self._row = row
        self._error = error
        self.closed = False

    def cursor(self):
        return _FakeCursor(self._row, error=self._error)

    def close(self):
        self.closed = True


def _install_fake_psycopg2(monkeypatch: pytest.MonkeyPatch, connect_fn):
    mod = types.ModuleType("psycopg2")
    mod.connect = connect_fn  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "psycopg2", mod)


def test_bronze_cache_does_not_poison_on_transient_db_error_and_closes_conn(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://dev@localhost/nav")
    conns: list[_FakeConn] = []
    attempts = {"n": 0}

    def _connect(_url: str):
        attempts["n"] += 1
        if attempts["n"] == 1:
            c = _FakeConn(None, error=RuntimeError("transient failure"))
        else:
            c = _FakeConn(("tuscaloosa_0177256",))
        conns.append(c)
        return c

    _install_fake_psycopg2(monkeypatch, _connect)

    # First call fails transiently -> returns "" and MUST NOT poison cache.
    assert jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0177256", "municipality") == ""
    assert conns[0].closed is True

    # Second call retries, succeeds, and caches.
    assert (
        jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0177256", "municipality")
        == "tuscaloosa_0177256"
    )
    assert conns[1].closed is True

    # Third call hits cache without connecting again.
    assert (
        jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0177256", "municipality")
        == "tuscaloosa_0177256"
    )
    assert attempts["n"] == 2


def test_bronze_cache_caches_confirmed_miss_and_evicts_lru(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost/nav")
    monkeypatch.setattr(jid_mod, "_BRONZE_CACHE_MAX_ENTRIES", 2)
    attempts = {"n": 0}

    def _connect(_url: str):
        attempts["n"] += 1
        return _FakeConn(None)

    _install_fake_psycopg2(monkeypatch, _connect)

    assert jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100001", "municipality") == ""
    assert jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100001", "municipality") == ""
    assert attempts["n"] == 1

    jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100002", "municipality")
    jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100003", "municipality")
    assert attempts["n"] == 3

    # 0100001 was evicted, 0100003 stays cached.
    jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100003", "municipality")
    assert attempts["n"] == 3
    jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100001", "municipality")
    assert attempts["n"] == 4

    jid_mod._lookup_canonical_jurisdiction_id_from_bronze_cached.cache_clear()
    jid_mod.lookup_canonical_jurisdiction_id_from_bronze("0100003", "municipality")
    assert attempts["n"] == 5
