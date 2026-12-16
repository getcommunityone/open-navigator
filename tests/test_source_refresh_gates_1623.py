"""#1623: a source refresh is refused for every unsafe condition, and commands always target the local warehouse."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ingestion.sources.registry import Source

_P = Path(__file__).resolve().parents[1] / "api" / "batch_jobs" / "source_refresh.py"
_spec = importlib.util.spec_from_file_location("source_refresh_under_test", _P)
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)

LOCAL = "postgresql://u:p@localhost:5433/open_navigator"
SRC = Source("tpc", "TPC", ("bronze_jurisdiction_tpc",), (), ("-m", "ingestion.tpc.finance", "--fetch"), "free", 2.0, "u")


def ok(**kw):
    args = dict(enabled=True, free_gb=100.0, running_key=None, dsn=LOCAL)
    args.update(kw)
    return sr.blocked_reason(SRC, **args)


def test_allowed_when_everything_is_fine():
    assert ok() is None


@pytest.mark.parametrize(
    "kw,needle",
    [
        ({"enabled": False}, "SOURCES_ALLOW_LAUNCH"),
        ({"free_gb": 20.0}, "free on C:"),
        ({"free_gb": None}, "free on C:"),
        ({"running_key": "localview"}, "already running"),
        ({"dsn": None}, "local warehouse"),
    ],
)
def test_each_refusal_names_its_reason(kw, needle):
    assert needle in ok(**kw)


def test_billed_is_never_launchable():
    billed = Source("x", "X", ("bronze_x",), (), ("-m", "m"), "billed", 0.0, "u")
    assert "billed" in sr.blocked_reason(billed, enabled=True, free_gb=999.0, running_key=None, dsn=LOCAL)


def test_disk_threshold_includes_the_sources_own_size(monkeypatch):
    monkeypatch.setenv("SOURCES_MIN_FREE_GB", "30")
    assert ok(free_gb=31.0) is not None  # needs 30 + 2
    assert ok(free_gb=32.0) is None


def test_local_dsn_rejects_remote_hosts():
    assert sr.local_dsn({"OPEN_NAVIGATOR_DATABASE_URL": LOCAL}) == LOCAL
    assert sr.local_dsn({"OPEN_NAVIGATOR_DATABASE_URL": "postgresql://u:p@ep-x.neon.tech/db"}) is None
    assert sr.local_dsn({}) is None


def test_env_forces_every_db_variable_to_local():
    env = sr.local_env({"NEON_DATABASE_URL": "postgresql://prod", "PATH": "/bin"}, LOCAL)
    for k in ("NEON_DATABASE_URL_DEV", "NEON_DATABASE_URL", "NEON_DATABASE_URL_PROD", "DATABASE_URL"):
        assert env[k] == LOCAL
    assert env["PATH"] == "/bin"


def test_commands_download_then_load_and_never_dbt():
    lv = Source("localview", "LV", ("bronze_events_localview",), ("-m", "ingestion.localview.download"),
                ("-m", "ingestion.localview.events"), "free", 3.0, "u")
    cmds = sr.commands(lv, "/py")
    assert cmds == [["/py", "-m", "ingestion.localview.download"], ["/py", "-m", "ingestion.localview.events"]]
    assert sr.commands(SRC, "/py") == [["/py", "-m", "ingestion.tpc.finance", "--fetch"]]
    assert not any("dbt" in " ".join(c) for c in cmds)


def test_launch_switch_defaults_off(monkeypatch):
    monkeypatch.delenv("SOURCES_ALLOW_LAUNCH", raising=False)
    assert sr.launch_enabled() is False
    monkeypatch.setenv("SOURCES_ALLOW_LAUNCH", "yes")
    assert sr.launch_enabled() is True


def test_local_dsn_malformed_url_is_none():
    assert sr.local_dsn({"OPEN_NAVIGATOR_DATABASE_URL": "postgresql://u:p@[::1/db"}) is None


def test_openstates_dump_month_reads_the_restored_database_name():
    # #2183: only a copy named openstates_<yyyy>_<mm> has a known month; anything else is None, never a guess.
    restored = "postgresql://u:p@localhost:5433/openstates_2026_12"
    assert sr.openstates_dump_month({"OPENSTATES_DATABASE_URL": restored}) == "2026-12"
    assert sr.openstates_dump_month({"OPENSTATES_DATABASE_URL": "postgresql://u:p@localhost:5433/openstates"}) is None
    assert sr.openstates_dump_month({"OPENSTATES_DATABASE_URL": ""}) is None
    assert sr.openstates_dump_month({}) is None
