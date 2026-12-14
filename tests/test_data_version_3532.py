"""#3532: the served data's version for the response cache."""

from __future__ import annotations

import asyncio

import pytest

from api import data_version as dv


class _Conn:
    def __init__(self, value=None, fail=False):
        self.value, self.fail, self.args = value, fail, None

    async def fetchval(self, sql, *args, timeout=None):
        if self.fail:
            raise RuntimeError("relation away")
        self.args = args
        return self.value


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self, timeout=None):
        pool = self

        class _Ctx:
            async def __aenter__(self):
                return pool.conn

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


def _with(monkeypatch, conn):
    async def get_pool():
        return _Pool(conn)

    import api.routes.search_postgres as sp

    monkeypatch.setattr(sp, "get_db_pool", get_pool)


def test_version_is_the_write_count_over_the_served_schemas(monkeypatch):
    conn = _Conn(value=27875696)
    _with(monkeypatch, conn)
    monkeypatch.setattr(dv, "DB_SCHEMA", "gold")
    assert asyncio.run(dv.served_data_version()) == 27875696
    assert conn.args == (["gold", "public"],)
    assert "pg_stat_user_tables" in dv.DATA_VERSION_SQL


@pytest.mark.parametrize("conn", [_Conn(fail=True), _Conn(value=None)])
def test_a_failed_or_empty_read_is_none(monkeypatch, conn):
    _with(monkeypatch, conn)
    assert asyncio.run(dv.served_data_version()) is None
