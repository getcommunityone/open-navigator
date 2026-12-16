"""#2183: the optional source schedule is off by default and runs a due source once a day at most."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from ingestion.sources import scheduled
from ingestion.sources.registry import load_registry, schedule_enabled_keys

FIRST = date(2027, 1, 1)
ON = {"SOURCES_SCHEDULE_ENABLED": "openstates_monthly", "SOURCES_ALLOW_LAUNCH": "1"}


def _one(decisions, key="openstates_monthly"):
    return next(d for d in decisions if d.key == key)


def test_registry_schedules_only_the_monthly_openstates_refresh():
    reg = load_registry()
    assert {k for k, s in reg.items() if s.schedule} == {"openstates_monthly"}
    assert reg["openstates_monthly"].schedule == "monthly_first"


def test_enabled_keys_default_to_none():
    assert schedule_enabled_keys({}) == frozenset()
    assert schedule_enabled_keys({"SOURCES_SCHEDULE_ENABLED": " openstates_monthly , tpc,"}) == {"openstates_monthly", "tpc"}


def test_off_by_default_even_on_the_first():
    d = _one(scheduled.decide(load_registry(), today=FIRST, env={"SOURCES_ALLOW_LAUNCH": "1"}, free_gb=500, statuses=[]))
    assert not d.run and "schedule off" in d.reason


def test_runs_on_the_first_when_enabled():
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=ON, free_gb=500, statuses=[]))
    assert d.run


def test_not_due_on_other_days():
    d = _one(scheduled.decide(load_registry(), today=date(2027, 1, 2), env=ON, free_gb=500, statuses=[]))
    assert not d.run and "not due" in d.reason


def test_needs_launch_switch():
    env = {"SOURCES_SCHEDULE_ENABLED": "openstates_monthly"}
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=env, free_gb=500, statuses=[]))
    assert not d.run and "SOURCES_ALLOW_LAUNCH" in d.reason


def test_not_started_twice_the_same_day():
    st = [{"key": "openstates_monthly", "state": "failed", "started_at": "2027-01-01T06:00:00+00:00"}]
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=ON, free_gb=500, statuses=st))
    assert not d.run and "already started today" in d.reason


def test_waits_for_a_running_refresh():
    st = [{"key": "localview", "state": "running", "pid": 4242, "started_at": "2026-12-31T23:00:00+00:00"}]
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=ON, free_gb=500, statuses=st, alive=lambda pid: True))
    assert not d.run and "localview refresh already running" in d.reason
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=ON, free_gb=500, statuses=st, alive=lambda pid: False))
    assert d.run


@pytest.mark.parametrize("free", [None, 39.0])
def test_needs_free_disk(free):
    d = _one(scheduled.decide(load_registry(), today=FIRST, env=ON, free_gb=free, statuses=[]))
    assert not d.run and "GB free" in d.reason  # 30 GB floor + the source's 10 GB


def test_billed_source_cannot_have_a_schedule(tmp_path: Path):
    p = tmp_path / "r.yaml"
    p.write_text("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: billed, "
                 "expected_gb: 1, docs_url: u, schedule: monthly_first}\n")
    with pytest.raises(ValueError, match="billed"):
        load_registry(p)


def test_unknown_schedule_is_rejected(tmp_path: Path):
    p = tmp_path / "r.yaml"
    p.write_text("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: free, "
                 "expected_gb: 1, docs_url: u, schedule: weekly}\n")
    with pytest.raises(ValueError, match="schedule"):
        load_registry(p)


def test_main_lists_without_running(monkeypatch, tmp_path: Path):
    ran = []
    monkeypatch.setattr(scheduled.run_refresh, "run", lambda *a, **k: ran.append(k) or {"state": "ok"})
    for k, v in ON.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(scheduled, "free_gb", lambda path: 500.0)
    assert scheduled.main(["--today", "2027-01-01", "--status-dir", str(tmp_path)]) == 0
    assert ran == []
    assert scheduled.main(["--run", "--today", "2027-01-01", "--status-dir", str(tmp_path)]) == 0
    assert [k["key"] for k in ran] == ["openstates_monthly"]
    assert ran[0]["status_dir"] == tmp_path and ran[0]["job_id"].startswith("src_openstates_monthly_")
