"""#1623: /api/batch-jobs/sources lists sources and refuses unsafe refreshes. No DB, no subprocess, no network."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")
from fastapi import FastAPI  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOCAL = "postgresql://u:p@localhost:5433/open_navigator"


class Client:
    __test__ = False

    def __init__(self, app):
        self.app = app

    def req(self, m, url, **kw):
        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://t") as c:
                return await c.request(m, url, **kw)
        return asyncio.run(go())


@pytest.fixture()
def env(monkeypatch, tmp_path):
    auth = types.ModuleType("api.auth")
    auth.require_admin = lambda: None
    monkeypatch.setitem(sys.modules, "api.auth", auth)
    spec = importlib.util.spec_from_file_location("sources_under_test", ROOT / "api" / "routes" / "batch_job_sources.py")
    m = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, m)
    spec.loader.exec_module(m)
    launched = []
    monkeypatch.setattr(m, "_status_dir", lambda: tmp_path)
    tables = [t for s in m.load_registry().values() for t in s.bronze_tables]
    monkeypatch.setattr(m, "_table_stats", lambda reg: (
        {t: {"rows": None, "loaded": None} if "localview" in t else {"rows": 7, "loaded": "2026-12-01"} for t in tables}, False))
    monkeypatch.setattr(m.sr, "windows_free_gb", lambda path="/mnt/c": 100.0)
    monkeypatch.setattr(m.subprocess, "Popen", lambda argv, **kw: launched.append((argv, kw)) or types.SimpleNamespace(pid=1))
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", LOCAL)
    monkeypatch.setenv("SOURCES_ALLOW_LAUNCH", "1")
    app = FastAPI()
    app.include_router(m.router, prefix="/api")
    return m, Client(app), launched


def test_list_reports_real_counts_and_null_for_missing(env):
    _, c, _ = env
    r = c.req("GET", "/api/batch-jobs/sources")
    assert r.status_code == 200
    body = r.json()
    by = {s["key"]: s for s in body["sources"]}
    assert by["tpc"]["rows"] == {"bronze_jurisdiction_tpc": 7}
    assert by["localview"]["rows"] == {"bronze_events_localview": None}
    assert body["launch_enabled"] is True and body["disk_free_gb"] == 100.0


def test_dry_run_returns_commands_and_launches_nothing(env):
    _, c, launched = env
    r = c.req("POST", "/api/batch-jobs/sources/localview/refresh?dry_run=true")
    assert r.status_code == 200
    assert r.json()["started"] is False
    assert [cmd[1:] for cmd in r.json()["commands"]] == [["-m", "ingestion.localview.download"], ["-m", "ingestion.localview.events"]]
    assert launched == []


def test_real_launch_is_detached_with_local_env(env):
    _, c, launched = env
    r = c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false")
    assert r.status_code == 200 and r.json()["started"] is True
    argv, kw = launched[0]
    assert argv[1:3] == ["-m", "ingestion.sources.run_refresh"] and "--key" in argv and "tpc" in argv
    assert kw["start_new_session"] is True
    assert kw["env"]["NEON_DATABASE_URL"] == LOCAL and kw["env"]["DATABASE_URL"] == LOCAL


@pytest.mark.parametrize("setup,needle", [
    (lambda m, mp: mp.delenv("SOURCES_ALLOW_LAUNCH"), "SOURCES_ALLOW_LAUNCH"),
    (lambda m, mp: mp.setattr(m.sr, "windows_free_gb", lambda path="/mnt/c": 5.0), "free on C:"),
    (lambda m, mp: mp.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://u:p@ep.neon.tech/db"), "local warehouse"),
])
def test_refused_launches_return_409(env, monkeypatch, setup, needle):
    m, c, launched = env
    setup(m, monkeypatch)
    r = c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false")
    assert r.status_code == 409 and needle in r.json()["detail"]
    assert launched == []


def test_second_launch_while_running_is_refused(env, monkeypatch):
    m, c, launched = env
    monkeypatch.setattr(m.os, "kill", lambda pid, sig: None)
    assert c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false").status_code == 200
    r = c.req("POST", "/api/batch-jobs/sources/localview/refresh?dry_run=false")
    assert r.status_code == 409 and "already running" in r.json()["detail"]


def test_unknown_source_is_404(env):
    _, c, _ = env
    assert c.req("POST", "/api/batch-jobs/sources/nope/refresh?dry_run=true").status_code == 404


def test_popen_failure_marks_failed_and_does_not_block(env, monkeypatch, tmp_path):
    import json
    m, c, launched = env

    def boom(argv, **kw):
        raise OSError("no exec")
    monkeypatch.setattr(m.subprocess, "Popen", boom)
    monkeypatch.setattr(m.os, "kill", lambda pid, sig: None)  # even the API's own pid reads alive
    r = c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false")
    assert r.status_code == 500
    st = json.loads(next(tmp_path.glob("src_tpc_*.json")).read_text())
    assert st["state"] == "failed" and "no exec" in st["error"]
    monkeypatch.setattr(m.subprocess, "Popen", lambda argv, **kw: launched.append(argv) or types.SimpleNamespace(pid=1))
    r2 = c.req("POST", "/api/batch-jobs/sources/localview/refresh?dry_run=false")
    assert r2.status_code == 200


def test_launch_records_child_pid(env, tmp_path):
    import json
    _, c, _ = env
    assert c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false").status_code == 200
    assert json.loads(next(tmp_path.glob("src_tpc_*.json")).read_text())["pid"] == 1


def test_running_file_with_dead_pid_does_not_block(env, monkeypatch, tmp_path):
    import json
    m, c, _ = env
    (tmp_path / "src_tpc_20260101_000000.json").write_text(json.dumps({"key": "tpc", "state": "running", "pid": 999999}))

    def dead(pid, sig):
        raise ProcessLookupError
    monkeypatch.setattr(m.os, "kill", dead)
    assert m._running_key() is None
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    assert by["tpc"]["running"] is False
    assert c.req("POST", "/api/batch-jobs/sources/localview/refresh?dry_run=false").status_code == 200


def test_running_file_without_pid_is_not_running(env):
    import json
    m, _, _ = env
    assert m._is_running({"state": "running"}) is False


def test_latest_ignores_key_prefix_collisions(env, tmp_path):
    import json
    m, _, _ = env
    (tmp_path / "src_tpc_20260101_000000.json").write_text(json.dumps({"key": "tpc", "state": "ok"}))
    (tmp_path / "src_tpc_x_20260102_000000.json").write_text(json.dumps({"key": "tpc_x", "state": "failed"}))
    assert m._latest("tpc")["state"] == "ok"
    assert m._latest("tpc_x")["state"] == "failed"


def test_reaped_zombie_child_is_not_alive(env, monkeypatch):
    m, _, _ = env
    monkeypatch.setattr(m.os, "kill", lambda pid, sig: None)  # kill(pid, 0) succeeds on zombies
    monkeypatch.setattr(m.os, "waitpid", lambda pid, flags: (pid, 0))
    assert m._pid_alive(4242) is False


def test_running_child_and_non_child_pids_are_alive(env, monkeypatch):
    m, _, _ = env
    monkeypatch.setattr(m.os, "kill", lambda pid, sig: None)
    monkeypatch.setattr(m.os, "waitpid", lambda pid, flags: (0, 0))
    assert m._pid_alive(4242) is True

    def not_child(pid, flags):
        raise ChildProcessError
    monkeypatch.setattr(m.os, "waitpid", not_child)
    assert m._pid_alive(4242) is True


def test_pid_rewrite_does_not_clobber_child_final_state(env, monkeypatch, tmp_path):
    import json
    m, c, launched = env

    def popen(argv, **kw):  # the child finishes before the API records its pid
        f = next(tmp_path.glob("src_tpc_*.json"))
        f.write_text(json.dumps({"key": "tpc", "state": "ok"}))
        return types.SimpleNamespace(pid=77)
    monkeypatch.setattr(m.subprocess, "Popen", popen)
    assert c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false").status_code == 200
    assert json.loads(next(tmp_path.glob("src_tpc_*.json")).read_text()) == {"key": "tpc", "state": "ok"}


def test_load_date_is_listed_per_table_and_null_when_unknown(env):
    _, c, _ = env
    body = c.req("GET", "/api/batch-jobs/sources").json()
    by = {s["key"]: s for s in body["sources"]}
    assert by["tpc"]["loaded"] == {"bronze_jurisdiction_tpc": "2026-12-01"}
    assert by["localview"]["loaded"] == {"bronze_events_localview": None}
    # The same table dates the bills load, not the database restore that shares it.
    assert by["openstates"]["loaded"] == {"bronze_bills_openstates": "2026-12-01"}
    assert by["openstates_monthly"]["loaded"] == {"bronze_bills_openstates": None}
    assert body["pending"] is False


@pytest.mark.parametrize("dry_run", ["true", "false"])
def test_listed_only_source_is_never_previewed_or_launched(env, dry_run):
    _, c, launched = env
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    assert by["tpc"]["refreshable"] is True and by["hrsa"]["refreshable"] is False
    r = c.req("POST", f"/api/batch-jobs/sources/hrsa/refresh?dry_run={dry_run}")
    assert r.status_code == 409 and "only listed" in r.json()["detail"]
    assert launched == []


def test_row_counts_never_connect_when_dsn_is_remote(monkeypatch):
    psycopg2 = pytest.importorskip("psycopg2")
    spec = importlib.util.spec_from_file_location("sources_rc", ROOT / "api" / "routes" / "batch_job_sources.py")
    auth = types.ModuleType("api.auth")
    auth.require_admin = lambda: None
    monkeypatch.setitem(sys.modules, "api.auth", auth)
    m = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, m)
    spec.loader.exec_module(m)
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://u:p@ep-x.neon.tech/db")

    def boom(*a, **k):
        raise AssertionError("must not connect")
    monkeypatch.setattr(psycopg2, "connect", boom)
    stats, pending = m._table_stats(m.load_registry())
    assert pending is False
    assert stats["bronze_jurisdiction_tpc"] == {"rows": None, "loaded": None}


def test_running_file_with_dead_pid_reports_interrupted(env, monkeypatch, tmp_path):
    import json
    m, c, _ = env
    (tmp_path / "src_tpc_20260101_000000.json").write_text(
        json.dumps({"key": "tpc", "state": "running", "pid": 999999, "started_at": "2026-01-01T00:00:00+00:00"}))

    def dead(pid, sig):
        raise ProcessLookupError
    monkeypatch.setattr(m.os, "kill", dead)
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    assert by["tpc"]["last_state"] == "interrupted" and by["tpc"]["running"] is False
    assert by["tpc"]["last_refresh_at"] == "2026-01-01T00:00:00+00:00"


def test_router_requires_admin(env):
    m, _, _ = env
    assert any(d.dependency is m.require_admin for d in m.router.dependencies)


def test_openstates_monthly_source_is_listed_with_its_dump_month(env, monkeypatch):
    # #2183: the monthly refresh is a registered source; its argv is the registry constant, month "current".
    _, c, _ = env
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", "postgresql://u:p@localhost:5433/openstates_2026_12")
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    row = by["openstates_monthly"]
    assert row["dump_month"] == "2026-12"
    assert row["rows"] == {"bronze_bills_openstates": 7}
    assert by["tpc"]["dump_month"] is None
    r = c.req("POST", "/api/batch-jobs/sources/openstates_monthly/refresh", params={"dry_run": True})
    assert r.status_code == 200
    (cmd,) = r.json()["commands"]
    assert cmd[1:] == [
        "-m", "ingestion.openstates.restore", "--month", "current", "--download", "--repoint-env", ".env",
    ]
    assert not any("drop" in part.lower() for part in cmd)


def test_schedule_is_listed_and_off_by_default(env, monkeypatch):
    # #2183: the monthly refresh names its schedule; it is on only when SOURCES_SCHEDULE_ENABLED lists it.
    _, c, _ = env
    monkeypatch.delenv("SOURCES_SCHEDULE_ENABLED", raising=False)
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    assert by["openstates_monthly"]["schedule"] == "monthly_first"
    assert by["openstates_monthly"]["schedule_enabled"] is False
    assert by["tpc"]["schedule"] is None and by["tpc"]["schedule_enabled"] is False
    monkeypatch.setenv("SOURCES_SCHEDULE_ENABLED", "openstates_monthly,tpc")
    by = {s["key"]: s for s in c.req("GET", "/api/batch-jobs/sources").json()["sources"]}
    assert by["openstates_monthly"]["schedule_enabled"] is True
    assert by["tpc"]["schedule_enabled"] is False  # no schedule in the registry, so listing it turns nothing on
