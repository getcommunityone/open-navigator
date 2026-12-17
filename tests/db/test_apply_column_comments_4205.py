"""#4205: dbt descriptions become table and column comments, without a dbt rebuild.

Two places write them:
  * the `apply_column_comments` run-operation (dbt_project/macros/apply_column_comments.sql), whose SQL is rendered
    here with plain Jinja and run on a throwaway Postgres;
  * the publish tool (hosting.neon.sync_public_to_neon), which writes them again after each drop-and-rename swap.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest
from hosting.neon import sync_public_to_neon as sync

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_SQL = REPO_ROOT / "dbt_project/macros/apply_column_comments.sql"

QUOTED = "Kind of entity: 'place' or 'topic'; the question's text. Backslash \\n stays."


def _macros():
    raw = MACRO_SQL.read_text(encoding="utf-8")
    env = jinja2.Environment(extensions=["jinja2.ext.do"])
    return env.from_string(raw).module


def _sql(schema, identifier, kind, table_description, columns) -> str:
    return str(
        _macros().apply_column_comments_sql(
            schema, identifier, kind, table_description, columns
        )
    ).strip()


def test_macro_sql_quotes_names_and_descriptions() -> None:
    sql = _sql(
        "gold",
        'odd"name',
        "r",
        "It's a table.",
        [["entity_type", QUOTED], ['col"x', "plain"]],
    )
    lines = sql.splitlines()
    assert lines[0] == 'COMMENT ON TABLE "gold"."odd""name" IS \'It\'\'s a table.\';'
    assert lines[1] == (
        'COMMENT ON COLUMN "gold"."odd""name"."entity_type" IS '
        "'Kind of entity: ''place'' or ''topic''; the question''s text. Backslash \\n stays.';"
    )
    assert lines[2] == 'COMMENT ON COLUMN "gold"."odd""name"."col""x" IS \'plain\';'


@pytest.mark.parametrize(
    "kind, word",
    [("r", "TABLE"), ("p", "TABLE"), ("v", "VIEW"), ("m", "MATERIALIZED VIEW")],
)
def test_macro_sql_names_the_relation_kind(kind: str, word: str) -> None:
    assert _sql("public", "t", kind, "d", []).startswith(
        f'COMMENT ON {word} "public"."t" IS'
    )


def test_macro_sql_without_descriptions_is_empty() -> None:
    assert _sql("public", "t", "r", "", []) == ""
    assert _sql("public", "t", "r", "", [["a", "only a column"]]).startswith(
        "COMMENT ON COLUMN"
    )


def test_macro_is_called_by_no_model() -> None:
    """Calling it from a model would tie it to the nightly state:modified run (#4205)."""
    callers = [
        p
        for p in (REPO_ROOT / "dbt_project").rglob("*.sql")
        if p != MACRO_SQL
        and "dbt_packages" not in p.parts
        and re.search(r"apply_column_comments\s*\(", p.read_text())
    ]
    assert callers == []
    assert "persist_docs" not in (REPO_ROOT / "dbt_project/dbt_project.yml").read_text()


def _comments(cur, rel: str) -> dict:
    """{'': table comment, column: column comment} for one relation."""
    cur.execute("select obj_description(%s::regclass, 'pg_class')", (rel,))
    got = {"": cur.fetchone()[0]}
    cur.execute(
        "select attname, col_description(attrelid, attnum) from pg_attribute "
        "where attrelid = %s::regclass and attnum > 0 and not attisdropped and col_description(attrelid, attnum) is not null",
        (rel,),
    )
    got.update(cur.fetchall())
    return got


@pytest.mark.db
def test_macro_sql_runs_on_postgres(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'CREATE TEMP TABLE "odd""name" (entity_type text, "col""x" int)'
            )
            cur.execute(
                "SELECT nspname FROM pg_namespace WHERE oid = pg_my_temp_schema()"
            )
            temp_schema = cur.fetchone()[0]
            cur.execute(
                _sql(
                    temp_schema,
                    'odd"name',
                    "r",
                    "It's a table.",
                    [["entity_type", QUOTED], ['col"x', "x"]],
                )
            )
            got = _comments(cur, f'{temp_schema}."odd""name"')
        assert got[""] == "It's a table."
        assert got["entity_type"] == QUOTED
        assert got['col"x'] == "x"
    finally:
        conn.rollback()
        conn.close()


# --- The publish step -------------------------------------------------------------------------------------------


@pytest.mark.db
def test_publish_swap_keeps_comments(seeded_db: str) -> None:
    """_copy_one swaps a table in by drop-and-rename, then writes the comments again."""
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("DROP DATABASE IF EXISTS t4205_target")
        cur.execute("CREATE DATABASE t4205_target")
    target_dsn = seeded_db.replace("/postgres?", "/t4205_target?")
    local = psycopg2.connect(seeded_db)
    local.autocommit = True
    target = psycopg2.connect(target_dsn)
    try:
        with local.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS public.t4205_served")
            cur.execute(
                'CREATE TABLE public.t4205_served (entity_type text, "Mixed" int)'
            )
            cur.execute(
                "INSERT INTO public.t4205_served VALUES ('place', 1), ('topic', 2)"
            )
        with (
            target.cursor() as cur
        ):  # what the target serves now, with an old comment the swap drops
            cur.execute(
                'CREATE TABLE public.t4205_served (entity_type text, "Mixed" int)'
            )
            cur.execute("COMMENT ON TABLE public.t4205_served IS 'old'")
        target.commit()

        docs = {
            "t4205_served": (
                "It's served.",
                {"entity_type": QUOTED, "Mixed": "a mixed-case column", "gone": "x"},
            )
        }
        rows = sync._copy_one(local, target, "t4205_served", docs=docs)
        assert rows == 2
        with target.cursor() as cur:
            got = _comments(cur, "public.t4205_served")
        assert got == {
            "": "It's served.",
            "entity_type": QUOTED,
            "Mixed": "a mixed-case column",
        }

        # Without docs the swap still works; the table simply has no comment.
        assert sync._copy_one(local, target, "t4205_served") == 2
        with target.cursor() as cur:
            assert _comments(cur, "public.t4205_served")[""] is None
    finally:
        with local.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS public.t4205_served")
        local.close()
        target.close()
        with admin.cursor() as cur:
            cur.execute("DROP DATABASE IF EXISTS t4205_target")
        admin.close()


# --- The whole run-operation, with dbt's globals stubbed --------------------------------------------------------


class _Agate:
    def __init__(self, rows):
        self.rows = rows


def _run_macro(catalog_rows, nodes, dry_run):
    """Run apply_column_comments with fake graph / run_query / log. Returns (executed SQL, log lines)."""
    executed, logs = [], []

    def run_query(sql):
        executed.append(str(sql))
        return _Agate(catalog_rows if "pg_catalog.pg_class" in str(sql) else [])

    env = jinja2.Environment(extensions=["jinja2.ext.do"])
    env.globals.update(
        execute=True,
        target={"type": "postgres"},
        graph={"nodes": {n["unique_id"]: n for n in nodes}},
        run_query=run_query,
        log=lambda msg, info=False: logs.append(str(msg)) or "",
        none=None,
    )
    env.globals["return"] = lambda value: ""
    module = env.from_string(MACRO_SQL.read_text(encoding="utf-8")).module
    module.apply_column_comments(dry_run=dry_run)
    return executed[1:], logs  # [0] is the catalog read


def _node(uid, schema, alias, description, columns, materialized="table"):
    return {
        "unique_id": uid,
        "resource_type": "model",
        "schema": schema,
        "name": alias,
        "alias": alias,
        "config": {"materialized": materialized},
        "description": description,
        "columns": {c: {"name": c, "description": d} for c, d in columns.items()},
    }


NODES = [
    _node(
        "model.p.business",
        "gold",
        "business",
        "A business.",
        {"id": "It's the key.", "gone": "x", "blank": ""},
    ),
    _node("model.p.absent", "gold", "absent", "Not built.", {"id": "k"}),
    _node(
        "model.p.eph",
        "intermediate",
        "eph",
        "Ephemeral.",
        {"id": "k"},
        materialized="ephemeral",
    ),
]
CATALOG = [
    ("gold", "business", "r", "id"),
    ("gold", "business", "r", "blank"),
    ("public", "business", "v", "id"),  # the served copy of gold.business
]


def test_macro_writes_table_and_public_mirror_and_counts_skips() -> None:
    executed, logs = _run_macro(CATALOG, NODES, dry_run=False)
    statements = [s for s in executed if s != "commit"]
    assert len(statements) == 2 and executed.count("commit") == 2
    assert 'COMMENT ON TABLE "gold"."business" IS \'A business.\';' in statements[0]
    assert (
        'COMMENT ON COLUMN "gold"."business"."id" IS \'It\'\'s the key.\';'
        in statements[0]
    )
    assert 'COMMENT ON VIEW "public"."business"' in statements[1]
    assert "gone" not in "".join(statements) and "absent" not in "".join(statements)
    summary = logs[-1]
    assert "set 2 table and 2 column comment(s)" in summary
    assert (
        "skipped 1 model(s) not in the database" in summary
    )  # absent; ephemeral isn't looked for
    assert "1 column(s) with no description" in summary


@pytest.mark.parametrize("dry_run", [True, "true"])
def test_macro_dry_run_writes_nothing(dry_run) -> None:
    executed, logs = _run_macro(CATALOG, NODES, dry_run=dry_run)
    assert executed == []
    assert any(line.startswith("COMMENT ON TABLE") for line in logs)
    assert "dry run, nothing written" in logs[-1]
