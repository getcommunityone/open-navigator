"""#4089: each source's load date comes from its table, and a table is read again only after it changes. No database."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "api" / "batch_jobs" / "source_table_stats.py"
_spec = importlib.util.spec_from_file_location("source_table_stats_under_test", _P)
ts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ts)

TZ = "timestamp with time zone"


class FakeDb:
    """Answers the module's three queries from ``{table: {"sig", "columns", "rows", "loaded"}}`` and logs table reads."""

    def __init__(self, tables):
        self.tables, self.reads, self.fail = tables, [], set()

    def __call__(self, dsn):
        return self

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def close(self):
        pass

    def execute(self, sql, params=None):
        if "pg_class" in sql:
            self.out = [(t, self.tables[t]["sig"]) for t in params[0] if t in self.tables]
        elif "information_schema" in sql:
            self.out = list(self.tables[params[0]]["columns"].items())
        elif "count(*)" in sql:
            table = sql.split('bronze."')[1].rstrip('"')
            self.reads.append(table)
            if table in self.fail:
                raise RuntimeError("canceling statement due to statement timeout")
            self.out = [(self.tables[table]["rows"], self.tables[table]["loaded"] if "max(" in sql else None)]

    def fetchall(self):
        return self.out

    def fetchone(self):
        return self.out[0]


@pytest.fixture()
def db():
    return FakeDb({
        "bronze_a": {"sig": "1", "columns": {"id": "integer", "loaded_at": TZ}, "rows": 5, "loaded": "2026-12-01"},
        "bronze_b": {"sig": "1", "columns": {"id": "integer", "published_at": TZ}, "rows": 3, "loaded": "2026-01-01"},
    })


def stats(db, path, wanted=None):
    """One page visit; the background read runs inline after the visit's answer is known."""
    later = []
    out = ts.table_stats(wanted or {"bronze_a": "", "bronze_b": "", "bronze_gone": ""}, "dsn", path, connect=db,
                         start=lambda f, args: later.append((f, args)))
    for f, args in later:
        f(*args)
    return out


def test_first_visit_is_unknown_and_the_next_has_dates(db, tmp_path):
    path = tmp_path / "s.json"
    first, pending = stats(db, path)
    assert pending is True and first["bronze_a"] == {"rows": None, "loaded": None}
    second, pending = stats(db, path)
    assert pending is False
    assert second["bronze_a"] == {"rows": 5, "loaded": "2026-12-01"}
    assert second["bronze_b"] == {"rows": 3, "loaded": None}  # published_at is the record's own date, not a load date
    assert second["bronze_gone"] == {"rows": None, "loaded": None}


def test_a_table_is_read_again_only_after_it_changes(db, tmp_path, monkeypatch):
    path = tmp_path / "s.json"
    for _ in range(3):
        stats(db, path)
    assert sorted(db.reads) == ["bronze_a", "bronze_b"]
    db.tables["bronze_a"].update(sig="2", rows=6, loaded="2026-12-16")
    saved, pending = stats(db, path)  # read moments ago: rests first, so a busy loader doesn't cause a scan per poll
    assert pending is False and saved["bronze_a"]["rows"] == 5 and len(db.reads) == 2
    later = ts.time.time() + 61
    monkeypatch.setattr(ts.time, "time", lambda: later)
    saved, pending = stats(db, path)
    assert pending is True and saved["bronze_a"]["loaded"] == "2026-12-01"
    assert stats(db, path)[0]["bronze_a"] == {"rows": 6, "loaded": "2026-12-16"}
    assert db.reads[2:] == ["bronze_a"]


def test_a_table_that_cannot_be_read_stays_unknown_and_does_not_stop_the_rest(db, tmp_path):
    path = tmp_path / "s.json"
    db.fail = {"bronze_a"}
    stats(db, path)
    out, pending = stats(db, path)
    assert pending is False  # it rests instead of being tried on every poll
    assert out["bronze_a"] == {"rows": None, "loaded": None} and out["bronze_b"]["rows"] == 3


def test_a_named_column_wins_and_an_unreadable_saved_file_is_ignored(db, tmp_path):
    path = tmp_path / "s.json"
    path.write_text("{not json")
    stats(db, path, {"bronze_b": "published_at"})
    assert stats(db, path, {"bronze_b": "published_at"})[0]["bronze_b"]["loaded"] == "2026-01-01"
    assert json.loads(path.read_text())["bronze_b"]["column"] == "published_at"


def test_no_database_means_unknown(tmp_path):
    def down(dsn):
        raise OSError("connection refused")

    blank = {"bronze_a": {"rows": None, "loaded": None}}
    assert ts.table_stats({"bronze_a": ""}, None, tmp_path / "s.json", connect=down) == (blank, False)
    assert ts.table_stats({"bronze_a": ""}, "dsn", tmp_path / "s.json", connect=down) == (blank, False)


def test_pick_loaded_column_takes_dates_only_best_first():
    assert ts.pick_loaded_column("", {"ingestion_date": "date", "loaded_at": TZ}) == "loaded_at"
    assert ts.pick_loaded_column("", {"loaded_at": "text", "fetched_at": "timestamp without time zone"}) == "fetched_at"
    assert ts.pick_loaded_column("last_updated", {"loaded_at": TZ}) is None
