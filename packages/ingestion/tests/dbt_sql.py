"""Runs the project's real dbt SQL on a throwaway Postgres cluster, without dbt (#5560).

``server()`` makes the cluster and ``DbtSql`` renders a model or macro and runs it there. Neither ever touches a configured
database.
"""

from __future__ import annotations

import contextlib
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jinja2
import psycopg2

DBT = Path(__file__).resolve().parents[3] / "dbt_project"
BIN = next(
    (
        p
        for v in ("17", "16")
        if (p := Path(f"/usr/lib/postgresql/{v}/bin")).joinpath("initdb").is_file()
    ),
    None,
)
MACROS = ("block_group_name", "served_home_area", "publish_public_serving")
STUBS = """
{% macro grant_public_reader_relation(name) %}{% endmacro %}
{% macro meeting_document_served_content_sql() %}content{% endmacro %}
"""


@contextlib.contextmanager
def server() -> Iterator[str]:
    root = Path(
        tempfile.mkdtemp(prefix="pg5560-", dir="/tmp")
    )  # a short path: a socket's name has a limit
    ctl = [BIN / "pg_ctl", "-D", root / "data", "-l", root / "log", "-w"]
    try:
        subprocess.run(
            [BIN / "initdb", "-D", root / "data", "-U", "t", "-A", "trust"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [*ctl, "-o", f"-k {root} -c listen_addresses='' -c fsync=off", "start"],
            check=True,
            capture_output=True,
        )
        yield f"host={root} user=t"
    finally:
        subprocess.run([*ctl, "stop", "-m", "fast"], check=False, capture_output=True)
        shutil.rmtree(root, ignore_errors=True)


def new_database(admin_url: str) -> str:
    name = f"t{uuid.uuid4().hex}"
    conn = psycopg2.connect(f"{admin_url} dbname=postgres")
    conn.autocommit = True
    conn.cursor().execute(f"CREATE DATABASE {name}")
    conn.close()
    return f"{admin_url} dbname={name}"


class DbtSql:
    def __init__(self, cur: Any, **variables: Any) -> None:
        self.cur = cur
        self.variables = variables
        self.models = {p.stem: p for p in (DBT / "models").rglob("*.sql")}

    def ref(self, name: str) -> str:
        return f"{'staging' if 'staging' in self.models[name].parts else 'gold'}.{name}"

    def query(self, sql: str) -> Any:
        self.cur.execute(sql)
        return SimpleNamespace(rows=self.cur.fetchall() if self.cur.description else [])

    def exists(self, relation: str) -> bool:
        return self.query(f"select to_regclass('{relation}')").rows[0][0] is not None

    def render(self, source: str, config: dict[str, Any] | None = None) -> str:
        macros = STUBS + "".join(
            (DBT / "macros" / f"{m}.sql").read_text() for m in MACROS
        )
        adapter = SimpleNamespace(
            get_relation=lambda schema, identifier, **_: (
                self.exists(f"{schema}.{identifier}") or None
            )
        )
        return (
            jinja2.Environment(extensions=["jinja2.ext.do"])
            .from_string(macros + source)
            .render(
                ref=self.ref, source=lambda schema, name: f"{schema}.{name}", execute=True, run_query=self.query,
                adapter=adapter, target=SimpleNamespace(database="x"), log=lambda *_, **__: "",
                var=lambda name, default=None: self.variables.get(name, default),
                config=lambda **k: (config.update(k) if config is not None else None) or "", **{"return": lambda x: x},
            )
            .strip()
        )  # fmt: skip

    def build(self, name: str) -> None:
        """The model's pre-hooks, then the model: a view is replaced, a table is swapped for the new one, as dbt does."""
        config: dict[str, Any] = {}
        sql = self.render(self.models[name].read_text(), config)
        for hook in config.get("pre_hook", []):
            self.cur.execute(self.render(hook))
        relation = self.ref(name)
        if config["materialized"] == "view":
            self.cur.execute(f"create or replace view {relation} as {sql}")
            return
        schema, table = relation.split(".")
        self.cur.execute(f"create table {schema}.{table}__new as {sql}")
        if self.exists(
            relation
        ):  # kept under another name, so the public views need no rebuild until they are published
            self.cur.execute(
                f"alter table {relation} rename to {table}__old_{uuid.uuid4().hex[:8]}"
            )
        self.cur.execute(f"alter table {schema}.{table}__new rename to {table}")
        for index in config.get("indexes", []):
            self.cur.execute(
                f"create index on {relation} ({', '.join(index['columns'])})"
            )

    def publish(self, **variables: Any) -> None:
        self.variables = variables
        self.render("{{ publish_public_serving() }}")
