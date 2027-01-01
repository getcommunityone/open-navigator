"""#783: ensure_declared_foreign_keys restores declared FKs that a CASCADE drop removed.

Renders the dbt macro with plain Jinja against a fake graph and a fake database, so
the logic (what it adds, what it skips, that it never deletes) is checked without
dbt or Postgres.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "dbt_project" / "macros" / "ensure_declared_foreign_keys.sql"


class _Result:
    def __init__(self, rows):
        self.rows = rows


class _Db:
    """Answers the macro's catalog queries from flags; records every statement."""

    def __init__(self, *, tables_exist=True, fk_present=False, parent_unique=True, orphans=0, stale=()):
        self.tables_exist = tables_exist
        self.stale = list(stale)
        self.fk_present = fk_present
        self.parent_unique = parent_unique
        self.orphans = orphans
        self.statements: list[str] = []

    def run_query(self, sql: str):
        self.statements.append(sql)
        s = " ".join(sql.split())
        if "to_regclass" in s:
            return _Result([[self.tables_exist]])
        if "s.contype = 'f'" in s:
            return _Result([[n] for n in self.stale])
        if "c.contype = 'f'" in s:
            return _Result([[1]] if self.fk_present else [])
        if "ix.indisunique" in s:
            return _Result([[1]] if self.parent_unique else [])
        if s.startswith("select count(*)"):
            return _Result([[self.orphans]])
        return _Result([])

    @property
    def alters(self) -> list[str]:
        return [s for s in self.statements if s.strip().lower().startswith("alter table")]


def _node(name, *, schema="gold", constraints=None, columns=None, materialized="table"):
    return {
        "resource_type": "model",
        "name": name,
        "alias": name,
        "schema": schema,
        "config": {"materialized": materialized},
        "constraints": constraints or [],
        "columns": columns or {},
    }


def _render(db: _Db, *, dry_run=False, to='"postgres"."gold"."jurisdictions"', child=None):
    child = child or _node(
        "bills",
        constraints=[
            {
                "type": "foreign_key",
                "columns": ["jurisdiction_id"],
                "to": to,
                "to_columns": ["jurisdiction_id"],
            }
        ],
    )
    parent = _node("jurisdictions")
    logs: list[str] = []
    env = jinja2.Environment(extensions=["jinja2.ext.do"])
    src = MACRO.read_text(encoding="utf-8")
    ctx = {
        "execute": True,
        "target": SimpleNamespace(type="postgres"),
        "graph": SimpleNamespace(nodes={"model.p.bills": child, "model.p.jurisdictions": parent}),
        "run_query": db.run_query,
        "adapter": SimpleNamespace(quote=lambda c: f'"{c}"'),
        "modules": SimpleNamespace(re=re),
        "log": lambda msg, info=False: logs.append(msg) or "",
        "return": lambda v: v,
    }
    template = env.from_string(src + "{{ ensure_declared_foreign_keys(dry_run) }}")
    template.render(dry_run=dry_run, **ctx)
    return logs


@pytest.mark.parametrize("to", ['"postgres"."gold"."jurisdictions"', "ref('jurisdictions')", 'gold.jurisdictions'])
def test_macro_reads_the_parent_from_every_form_of_to(to):
    """dbt hands the graph a rendered relation, not ref(...): found with a real dbt run (#783)."""
    db = _Db()
    _render(db, to=to)
    assert len(db.alters) == 1 and "references gold.jurisdictions" in db.alters[0]


def test_macro_adds_missing_foreign_key():
    db = _Db()
    logs = _render(db)
    assert len(db.alters) == 1
    alter = db.alters[0]
    assert "gold.bills" in alter and "references gold.jurisdictions" in alter
    assert "foreign key (jurisdiction_id)" in alter
    assert any("1 added" in line for line in logs)


def test_macro_skips_and_names_a_child_with_orphans():
    db = _Db(orphans=12)
    logs = _render(db)
    assert db.alters == []
    assert any("12 orphan row(s); not added" in line for line in logs)


def test_macro_never_deletes_anything():
    db = _Db(orphans=5)
    _render(db)
    assert not any(re.search(r"\b(delete|truncate|drop)\b", s, re.IGNORECASE) for s in db.statements)


def test_macro_leaves_an_existing_key_alone_whatever_its_name():
    db = _Db(fk_present=True)
    logs = _render(db)
    assert db.alters == []
    assert any("1 already present" in line for line in logs)


def test_macro_skips_when_parent_has_no_unique_key():
    db = _Db(parent_unique=False)
    logs = _render(db)
    assert db.alters == []
    assert any("has no unique key" in line for line in logs)


def test_macro_skips_when_tables_not_built():
    db = _Db(tables_exist=False)
    logs = _render(db)
    assert db.alters == []
    assert any("not built yet" in line for line in logs)


def test_dry_run_reports_but_does_not_alter():
    db = _Db()
    logs = _render(db, dry_run=True)
    assert db.alters == []
    assert any("(dry run): 1 added" in line for line in logs)


def test_macro_is_wired_into_on_run_end():
    cfg = (ROOT / "dbt_project" / "dbt_project.yml").read_text(encoding="utf-8")
    assert "ensure_declared_foreign_keys()" in cfg


def test_macro_repoints_a_key_left_on_a_dbt_old_copy_of_the_parent():
    """#3385: a same-named key on a `<parent>__dbt_old_*` copy made the add fail with "already exists"."""
    db = _Db(stale=["bills_jurisdiction_id_fkey"])
    logs = _render(db)
    assert len(db.alters) == 1
    alter = db.alters[0]
    # One statement: the stale key goes and the live one comes in, so the child never lacks its key.
    assert (
        'drop constraint if exists "bills_jurisdiction_id_fkey", add constraint "bills_jurisdiction_id_fkey"'
        in alter
    )
    assert "references gold.jurisdictions (jurisdiction_id)" in alter
    assert any("0 added, 1 repointed" in line for line in logs)
    assert any("repointed gold.bills(jurisdiction_id)" in line for line in logs)
    # Only a constraint is removed: never rows, never a table.
    assert not any(re.search(r"\b(delete|truncate)\b|\bdrop\s+table\b", st, re.IGNORECASE) for st in db.statements)


def test_macro_removes_every_stale_key_on_the_same_columns():
    db = _Db(stale=["bills__dbt_tmp_jurisdiction_id_fkey", "bills_jurisdiction_id_fkey"])
    _render(db)
    assert db.alters[0].count("drop constraint if exists") == 2


def test_stale_key_query_matches_the_name_and_dbt_copies_of_the_parent():
    db = _Db(stale=["bills_jurisdiction_id_fkey"])
    _render(db)
    q = " ".join(next(st for st in db.statements if "s.contype = 'f'" in st).split())
    assert "s.conname = 'bills_jurisdiction_id_fkey'" in q
    assert r"like 'jurisdictions\_\_dbt\_%'" in q
    assert "s.conrelid = 'gold.bills'::regclass" in q


def test_dry_run_reports_a_repoint_but_does_not_alter():
    db = _Db(stale=["bills_jurisdiction_id_fkey"])
    logs = _render(db, dry_run=True)
    assert db.alters == []
    assert any("(dry run): 0 added, 1 repointed" in line for line in logs)


def test_ballot_measures_primary_key_is_declared():
    pk = (ROOT / "dbt_project" / "macros" / "ensure_gold_primary_keys.sql").read_text(encoding="utf-8")
    assert "'table': 'ballot_measures'" in pk


def test_macro_adds_a_deferred_key_that_dbt_does_not_build():
    """#6022: a column's config.meta.deferred_foreign_key is added after the run, like any declared key."""
    column = {
        "name": "jurisdiction_id",
        "constraints": [],
        "config": {"meta": {"deferred_foreign_key": {"to": "jurisdictions", "to_column": "jurisdiction_id"}}},
    }
    db = _Db()
    _render(db, child=_node("event", columns={"jurisdiction_id": column}))
    assert len(db.alters) == 1
    assert "alter table gold.event " in db.alters[0]
    assert "foreign key (jurisdiction_id) references gold.jurisdictions (jurisdiction_id)" in db.alters[0]
