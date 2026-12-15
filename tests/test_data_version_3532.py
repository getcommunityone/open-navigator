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


def test_version_hashes_each_served_table_id_and_write_count(monkeypatch):
    conn = _Conn(value="f941e286b0f28e0f8f12f56ae3eaca06")
    _with(monkeypatch, conn)
    monkeypatch.setattr(dv, "DB_SCHEMA", "gold")
    assert asyncio.run(dv.served_data_version()) == "f941e286b0f28e0f8f12f56ae3eaca06"
    assert conn.args == (["gold", "public"], list(dv.RUNTIME_WRITTEN_TABLES))
    # A rebuilt table has a new id, so a rebuild that writes as many rows as before still changes the version.
    assert (
        "relid" in dv.DATA_VERSION_SQL and "pg_stat_user_tables" in dv.DATA_VERSION_SQL
    )


@pytest.mark.parametrize("conn", [_Conn(fail=True), _Conn(value=None)])
def test_a_failed_or_empty_read_is_none(monkeypatch, conn):
    _with(monkeypatch, conn)
    assert asyncio.run(dv.served_data_version()) is None
