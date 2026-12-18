"""#2110: the finder and validator files land as typed bronze rows (files only, no database)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from ingestion.ballot_locations import load_bronze as lb


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_candidate_rows_typed_and_deduped(tmp_path):
    p = _write(tmp_path / "state_AL.json", [
        {"scope": "state:AL", "url": "https://sos.alabama.gov/b", "rank": 2, "score": 1.5, "page_score": 1,
         "link_score": 0.5, "depth": 1, "found_at": "2026-12-16T10:00:00+00:00"},
        {"scope": "state:AL", "url": "https://sos.alabama.gov/a", "rank": 1, "score": "3", "page_score": 2,
         "link_score": 1, "depth": 0, "found_at": "2026-12-16T10:00:00+00:00"},
        {"scope": "state:AL", "url": "https://sos.alabama.gov/a", "rank": 3, "score": 0},
        {"scope": "state:AL", "url": "", "rank": 4},
    ])
    rows = lb.candidate_rows(p)
    assert [(r["url"], r["rank"]) for r in rows] == [("https://sos.alabama.gov/a", 1), ("https://sos.alabama.gov/b", 2)]
    assert rows[0]["score"] == 3.0 and isinstance(rows[0]["found_at"], datetime)
    assert rows[0]["source_file"] == "state_AL.json"


def test_validation_rows_carry_run_and_evidence(tmp_path):
    p = _write(tmp_path / "state_AL.json", {
        "scope": "state:AL", "validated_at": "2026-12-16T11:00:00+00:00", "bar": 0.9, "passes_bar": True,
        "best_page": "https://sos.alabama.gov/a", "location": "https://sos.alabama.gov/a",
        "results": [
            {"key": "AL-2024-1", "title": "Amendment One title", "label": "Amendment 1", "year": 2024,
             "matched": True, "url": "https://sos.alabama.gov/a", "how": "label", "passage": "Amendment 1 ... 2024"},
            {"key": "AL-2022-3", "title": "Another", "label": None, "year": "2022", "matched": False,
             "url": "https://ignored", "how": None, "passage": None},
        ],
    })
    rows = lb.validation_rows(p)
    assert [r["measure_key"] for r in rows] == ["AL-2024-1", "AL-2022-3"]
    assert rows[0]["matched"] and rows[0]["url"] == "https://sos.alabama.gov/a" and rows[0]["passage"]
    assert rows[1]["url"] is None and rows[1]["election_year"] == 2022  # no URL without a match
    assert all(r["chosen_url"] == "https://sos.alabama.gov/a" and r["passes_bar"] and r["bar"] == 0.9 for r in rows)


def test_below_bar_run_keeps_chosen_page_but_not_passing(tmp_path):
    p = _write(tmp_path / "county_AL_Jefferson.json", {
        "scope": "county:AL:Jefferson", "passes_bar": False, "best_page": "https://jccal.org/x", "location": None,
        "results": [{"key": "k", "title": "t", "year": 2024, "matched": False}],
    })
    (row,) = lb.validation_rows(p)
    assert row["passes_bar"] is False and row["chosen_url"] == "https://jccal.org/x"


def test_bad_scope_is_refused(tmp_path):
    p = _write(tmp_path / "x.json", [{"scope": "city:Somewhere", "url": "https://a", "rank": 1}])
    with pytest.raises(ValueError):
        lb.candidate_rows(p)


def test_read_dir_and_dry_run(tmp_path, capsys):
    cdir, vdir = tmp_path / "c", tmp_path / "v"
    _write(cdir / "state_AL.json", [{"scope": "state:AL", "url": "https://a", "rank": 1}])
    _write(cdir / "state_GA.json", [{"scope": "state:GA", "url": "https://b", "rank": 1}])
    assert lb.read_dir(cdir, lb.candidate_rows)[0] == ["state:AL", "state:GA"]
    assert lb.read_dir(tmp_path / "missing", lb.candidate_rows) == ([], [])
    assert lb.main(["--dry-run", "--candidates-dir", str(cdir), "--validation-dir", str(vdir)]) == 0
    out = capsys.readouterr().out
    assert "candidates: 2 rows in 2 scope(s)" in out and "validation: 0 rows in 0 scope(s)" in out


def test_replace_deletes_only_loaded_scopes():
    import asyncio

    calls = []

    class _Session:
        async def execute(self, stmt, params=None):
            calls.append((str(stmt), params))

    rows = [{"scope": "state:AL", "url": "https://a"}]
    n = asyncio.run(lb._replace(_Session(), lb.CANDIDATE_TABLE, lb.CREATE_CANDIDATE_SQL, lb.INSERT_CANDIDATE_SQL,
                                ["state:AL"], rows))
    assert n == 1
    deletes = [c for c in calls if c[0].startswith("DELETE")]
    assert deletes == [(f"DELETE FROM {lb.CANDIDATE_TABLE} WHERE scope = ANY(:scopes)", {"scopes": ["state:AL"]})]
    assert calls[-1][1] == rows
