"""The nightly rebuild guard (#1825): no protected model in the selection, no silent shrink. No warehouse."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hosting import nightly_guard as ng


def _model(name, deps=(), schema="gold", materialized="table", tags=()):
    return {
        f"model.p.{name}": {
            "resource_type": "model",
            "name": name,
            "schema": schema,
            "tags": list(tags),
            "config": {"materialized": materialized, "tags": list(tags)},
            "depends_on": {"nodes": [f"model.p.{d}" for d in deps]},
        }
    }


def _manifest():
    nodes = {}
    for m in (
        _model("stg_meetings", schema="staging", materialized="view"),
        _model("bills", tags=[ng.PROTECTED_TAG]),
        _model("int_meeting", ["stg_meetings"], schema="intermediate"),
        _model("meeting_browse", ["int_meeting"]),
        _model("event_decision", ["int_meeting", "bills"], materialized="incremental"),
        _model("job_claim", ["stg_meetings"], materialized="view"),
    ):
        nodes.update(m)
    return {"nodes": nodes}


def _write(tmp_path: Path, name: str, data) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(data) if not isinstance(data, str) else data)
    return p


def test_protected_models_come_from_the_tag_and_the_file(tmp_path):
    f = _write(tmp_path, "protected.txt", "# from the rebuild plan\n- `ballot_measures`\n\nmdm_person  # parcel owners\n")
    assert ng.read_protected_file(f) == {"ballot_measures", "mdm_person"}
    assert ng.protected_models(_manifest()) == {"bills"}
    assert ng.protected_models(_manifest(), ng.read_protected_file(f)) == {"bills", "ballot_measures", "mdm_person"}


def test_a_leading_plus_reaches_protected_ancestors():
    m = _manifest()
    assert ng.protected_in_selection(ng.selected_models(m, ["+meeting_browse"]), {"bills"}) == []
    sel = ng.selected_models(m, ["+meeting_browse", "+event_decision"])
    assert "bills" in sel
    assert ng.protected_in_selection(sel, ng.protected_models(m)) == ["bills"]


def test_check_selection_exit_codes(tmp_path):
    mf = _write(tmp_path, "manifest.json", _manifest())
    assert ng.main(["check-selection", "--manifest", str(mf), "--select", "+meeting_browse"]) == ng.EXIT_OK
    # one quoted argument, as the nightly command passes it
    assert ng.main(["check-selection", "--manifest", str(mf), "--select", "+meeting_browse +event_decision"]) == (
        ng.EXIT_PROTECTED
    )
    assert ng.main(["check-selection", "--manifest", str(tmp_path / "none.json"), "--select", "+x"]) == (
        ng.EXIT_CANNOT_CHECK
    )
    assert ng.main(["check-selection", "--manifest", str(mf), "--select", "+not_a_model"]) == ng.EXIT_CANNOT_CHECK


def test_models_file_checks_the_expanded_list_without_upstream(tmp_path):
    """#1825: ``dbt ls --selector nightly_safe`` drops protected ancestors; check that exact list."""
    mf = _write(tmp_path, "manifest.json", _manifest())
    safe = _write(tmp_path, "safe.txt", "meeting_browse\nint_meeting\nstg_meetings\n")
    assert ng.main(["check-selection", "--manifest", str(mf), "--models-file", str(safe)]) == ng.EXIT_OK
    # bills is protected; listing it alone fails even without walking to it from event_decision
    bad = _write(tmp_path, "bad.txt", "bills\n")
    assert ng.main(["check-selection", "--manifest", str(mf), "--models-file", str(bad)]) == ng.EXIT_PROTECTED
    assert ng.main(["check-selection", "--manifest", str(mf)]) == ng.EXIT_CANNOT_CHECK
    both = ["check-selection", "--manifest", str(mf), "--select", "+meeting_browse", "--models-file", str(safe)]
    assert ng.main(both) == ng.EXIT_CANNOT_CHECK


def test_counted_tables_for_names_skips_views_and_non_gold():
    tables = ng.counted_tables_for_names(_manifest(), ["meeting_browse", "stg_meetings", "job_claim", "bills"])
    assert tables == ["gold.bills", "gold.meeting_browse"]


def test_no_protected_list_is_never_called_safe(tmp_path):
    untagged = _manifest()
    for n in untagged["nodes"].values():
        n["tags"], n["config"]["tags"] = [], []
    mf = _write(tmp_path, "manifest.json", untagged)
    assert ng.main(["check-selection", "--manifest", str(mf), "--select", "+meeting_browse"]) == ng.EXIT_CANNOT_CHECK
    f = _write(tmp_path, "protected.txt", "bills\n")
    args = ["check-selection", "--manifest", str(mf), "--select", "+event_decision", "--protected-file", str(f)]
    assert ng.main(args) == ng.EXIT_PROTECTED


def test_only_gold_tables_are_counted():
    tables = ng.counted_tables(_manifest(), ["+event_decision", "+job_claim"])
    # views, staging and intermediate are left out; an incremental model is a table
    assert tables == ["gold.bills", "gold.event_decision"]


def test_shrink_rules():
    before = {"gold.a": 1000, "gold.b": 1000, "gold.c": 1000, "gold.d": 0, "gold.e": None}
    after = {"gold.a": 950, "gold.b": 899, "gold.d": 0, "gold.e": 10, "gold.new": 5}
    out = ng.shrunk_tables(before, after, 0.10)
    assert [s.table for s in out] == ["gold.b", "gold.c"]  # 5% is fine, 10.1% isn't, a vanished table is
    assert out[0].describe() == "gold.b: 1,000 → 899 rows (10.1% fewer)"
    assert out[1].describe() == "gold.c: 1,000 rows before, missing after"
    assert out[1].share_lost == 1.0


def test_compare_exit_codes(tmp_path):
    b = _write(tmp_path, "before.json", {"counted_at": "x", "counts": {"gold.a": 100}})
    ok = _write(tmp_path, "ok.json", {"counts": {"gold.a": 95}})
    bad = _write(tmp_path, "bad.json", {"counts": {"gold.a": 50}})
    assert ng.main(["compare", str(b), str(ok)]) == ng.EXIT_OK
    assert ng.main(["compare", str(b), str(bad)]) == ng.EXIT_SHRANK
    assert ng.main(["compare", str(b), str(bad), "--max-shrink", "0.6"]) == ng.EXIT_OK


class _Cur:
    def __init__(self, existing):
        self.existing = existing
        self.sql: list[str] = []
        self._row = None

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if "to_regclass" in sql:
            self._row = (params[0] in self.existing,)
        else:
            self._row = (self.existing[next(k for k in self.existing if k in sql)],)

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, cur):
        self.cur = cur
        self.closed = False

    def cursor(self):
        return self.cur

    def close(self):
        self.closed = True


def test_count_rows_is_read_only_and_marks_missing_tables():
    cur = _Cur({'"gold"."bills"': 42})
    conn = _Conn(cur)
    counts = ng.count_rows(["gold.bills", "gold.gone"], lambda: conn)
    assert counts == {"gold.bills": 42, "gold.gone": None}
    assert conn.closed
    assert all(s.lstrip().upper().startswith("SELECT") for s in cur.sql)


def test_counts_needs_the_local_warehouse_not_neon(tmp_path, monkeypatch):
    for var in ("LOCAL_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://neon.example/db")
    assert ng.database_url() is None
    mf = _write(tmp_path, "manifest.json", _manifest())
    args = ["counts", "--manifest", str(mf), "--select", "+meeting_browse", "--out", str(tmp_path / "c.json")]
    assert ng.main(args) == ng.EXIT_CANNOT_CHECK


@pytest.mark.parametrize("bad", ["+meeting_browse+"])
def test_downstream_selection_is_refused(tmp_path, bad):
    mf = _write(tmp_path, "manifest.json", _manifest())
    assert ng.main(["check-selection", "--manifest", str(mf), "--select", bad]) == ng.EXIT_CANNOT_CHECK
