"""#2345: removing a swap's __dbt_backup never waits on a locked FK parent (and so never stalls readers)."""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MACRO_SQL = ROOT / "dbt_project" / "macros" / "drop_backup_no_wait.sql"


def _render(schema: str, identifier: str, *, is_table: bool = True, timeout: str = "150ms", attempts: int = 2) -> str:
    jinja2 = pytest.importorskip("jinja2")
    text = MACRO_SQL.read_text(encoding="utf-8")
    m = re.search(r"\{%-?\s*macro\s+postgres__drop_relation\([^)]*\)\s*-?%\}(.*?)\{%-?\s*endmacro\s*-?%\}", text, re.S)
    assert m
    body = re.sub(r"\{#.*?#\}", "", m.group(1), flags=re.S)
    body = re.sub(r"\{%-?\s*call\s+statement\([^)]*\)\s*-?%\}", "", body)
    body = re.sub(r"\{%-?\s*endcall\s*-?%\}", "", body)

    class _Rel:
        def __init__(self) -> None:
            self.schema, self.identifier, self.is_table = schema, identifier, is_table

    values = {"backup_drop_lock_timeout": timeout, "backup_drop_max_attempts": attempts}
    return jinja2.Template(body).render(
        relation=_Rel(),
        var=lambda name, default=None: values.get(name, default),
        default__drop_relation=lambda rel: f"-- DEFAULT DROP {rel.schema}.{rel.identifier}",
    )


def test_only_backups_get_the_no_wait_path():
    assert "-- DEFAULT DROP gold.event" in _render("gold", "event")
    assert "-- DEFAULT DROP gold.v__dbt_backup" in _render("gold", "v__dbt_backup", is_table=False)
    sql = _render("gold", "event__dbt_backup")
    assert "lock_not_available" in sql and "pg_sleep(5)" in sql
    assert "event__dbt_old_" in sql and "rename to" in sql


def _pg_connect():
    psycopg2 = pytest.importorskip("psycopg2")
    url = (os.getenv("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    if not url:
        pytest.skip("No local Postgres URL configured")
    try:
        return psycopg2.connect(url)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"Postgres not reachable: {e}")


@pytest.fixture
def scratch():
    schema = f"_test_backup_drop_2345_{os.getpid()}"
    conn = _pg_connect()
    with conn.cursor() as cur:
        cur.execute(f'drop schema if exists "{schema}" cascade')
        cur.execute(f'create schema "{schema}"')
        cur.execute(f'create table "{schema}".parent (id int primary key)')
        cur.execute(f'insert into "{schema}".parent values (1)')
        cur.execute(
            f'create table "{schema}".child__dbt_backup (id int references "{schema}".parent (id))'
        )
    conn.commit()
    try:
        yield schema, conn
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute(f'drop schema if exists "{schema}" cascade')
        conn.commit()
        conn.close()


def _tables(conn, schema: str) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            "select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
            "where n.nspname = %s and c.relkind = 'r'",
            (schema,),
        )
        rows = {r[0] for r in cur.fetchall()}
    conn.commit()
    return rows


def test_live_locked_parent_renames_backup_aside_and_readers_never_wait(scratch):
    schema, conn = scratch
    holder = _pg_connect()  # a long build holding the FK parent, like a contract-FK create table
    reader = _pg_connect()
    try:
        with holder.cursor() as h:
            h.execute(f'lock table "{schema}".parent in share row exclusive mode')

        waits: list[float] = []

        def read_parent() -> None:
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                t0 = time.monotonic()
                with reader.cursor() as r:
                    r.execute(f'select count(*) from "{schema}".parent')
                    r.fetchall()
                reader.commit()
                waits.append(time.monotonic() - t0)
                time.sleep(0.05)

        t = threading.Thread(target=read_parent)
        t.start()
        with conn.cursor() as cur:
            cur.execute(_render(schema, "child__dbt_backup", timeout="150ms", attempts=2))
        conn.commit()
        t.join()

        names = _tables(conn, schema)
        assert "child__dbt_backup" not in names  # the name is free for the next swap
        assert any(n.startswith("child__dbt_old_") for n in names)  # set aside for a later run
        assert waits and max(waits) < 1.0  # readers of the parent were never queued behind it
    finally:
        holder.rollback()
        holder.close()
        reader.close()


def test_live_free_parent_drops_backup_and_earlier_leftovers(scratch):
    schema, conn = scratch
    with conn.cursor() as cur:
        cur.execute(f'create table "{schema}".child__dbt_old_20261207000000 (id int)')
    conn.commit()
    with conn.cursor() as cur:
        cur.execute(_render(schema, "child__dbt_backup"))
    conn.commit()
    assert _tables(conn, schema) == {"parent"}
