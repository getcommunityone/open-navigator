"""Last N days window for batch launches and the launch preview (#2988). Mocked: no DB, no YouTube, no model."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Self

import pytest
from fastapi import FastAPI

from api.batch_jobs import launch_preview as lp
from api.routes import batch_jobs as bj
from tests.test_batch_job_cohorts import TestClient


@pytest.fixture()
def fake_scripts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    script = tmp_path / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
    script.parent.mkdir(parents=True)
    script.write_text("#!/bin/bash\n", encoding="utf-8")
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_LAUNCH_SCRIPT", str(script.relative_to(tmp_path)))
    return tmp_path


def test_days_reaches_the_script_as_env(fake_scripts: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAYS", "99")  # an inherited value must never leak through
    _argv, env = bj._build_launch_argv(
        "captions", states=["AL"], cohort="all", n=10, parallel=1, days=14
    )
    assert env["DAYS"] == "14"
    _argv, env = bj._build_launch_argv(
        "captions", states=["AL"], cohort="all", n=10, parallel=1
    )
    assert "DAYS" not in env


def test_run_all_chain_inherits_days(fake_scripts: Path) -> None:
    (fake_scripts / bj._DISCOVER_SCRIPT).parent.mkdir(parents=True, exist_ok=True)
    (fake_scripts / bj._DISCOVER_SCRIPT).write_text("#\n", encoding="utf-8")
    _argv, env = bj._build_launch_argv(
        "all", states=["AL"], cohort="all", n=10, parallel=1, days=7
    )
    assert env["DAYS"] == "7"


def test_launch_request_bounds() -> None:
    assert bj.LaunchRequest(days=1).days == 1
    assert bj.LaunchRequest(days=365).days == 365
    assert bj.LaunchRequest().days is None
    for bad in (0, 366, -3):
        with pytest.raises(ValueError):
            bj.LaunchRequest(days=bad)


def test_spawn_remembers_days_and_auto_resume_reuses_it(
    fake_scripts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    envs: list[dict[str, str]] = []

    def fake_popen(argv: Any, **kw: Any) -> Any:
        envs.append(kw["env"])
        return type("P", (), {"pid": 4242})()

    monkeypatch.setattr(bj.subprocess, "Popen", fake_popen)
    meta = bj._spawn_launch(
        "captions", states=["AL"], cohort="all", n=10, parallel=1, days=14
    )
    assert meta["days"] == 14
    assert envs[-1]["DAYS"] == "14"

    # Auto-resume: the dead launch's meta carries days, so the respawn gets it too.
    dead = {**meta, "pid": None, "exit_path": str(fake_scripts / "none.exit")}
    written: list[Any] = []
    monkeypatch.setattr(bj, "_read_launches", lambda: [dead])
    monkeypatch.setattr(bj, "_write_launches", lambda ls: written.extend(ls))
    monkeypatch.setattr(bj, "_auto_resume_enabled", lambda: True)
    monkeypatch.setattr(bj, "_vpn_tunnel_up_for_resume", lambda: True)
    monkeypatch.setattr(bj, "_launch_stalled", lambda *_a, **_k: False)
    monkeypatch.setattr(bj, "_pid_alive", lambda _p: False)
    resumed, _note = bj._maybe_auto_resume_launches("")
    assert resumed == ["captions"]
    assert envs[-1]["DAYS"] == "14"
    assert written[-1]["days"] == 14


# --- the CLIs: --days reaches the SQL, before the per-place cap -----------------------------------------------------


def test_days_window_sql_is_one_param_on_upload_then_meeting_date() -> None:
    from llm.gemini.browser_policy_analysis import days_window_sql

    sql = days_window_sql("y")
    assert sql.count("%s") == 1
    assert "y.published_at::date" in sql and "y.event_date::date" in sql


class _Cur:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        if "SELECT" in sql.upper():
            self.sink["sql"] = sql
            self.sink["params"] = params

    def fetchall(self) -> list[Any]:
        return []


class _Conn:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def cursor(self, **_k: Any) -> _Cur:
        return _Cur(self.sink)

    def close(self) -> None:
        return None


def test_fetch_pending_videos_applies_days_before_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import psycopg2
    from scrapers.youtube.backfill_jurisdiction_transcripts import fetch_pending_videos

    sink: dict[str, Any] = {}
    monkeypatch.setattr(psycopg2, "connect", lambda *_a, **_k: _Conn(sink))
    fetch_pending_videos("dsn", "j1", limit=10, skip_bronze=False, days=14)
    sql = sink["sql"]
    assert sql.index("CURRENT_DATE") < sql.index("LIMIT")
    assert sink["params"] == ["j1", 14, 10]
    fetch_pending_videos("dsn", "j1", limit=10, skip_bronze=False)
    assert "CURRENT_DATE" not in sink["sql"]


def test_fetch_videos_applies_days_before_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import psycopg2
    from llm.gemini.browser_policy_analysis import fetch_videos

    sink: dict[str, Any] = {}
    monkeypatch.setattr(psycopg2, "connect", lambda *_a, **_k: _Conn(sink))
    fetch_videos("dsn", "j1", limit=10, only_has_transcript=True, days=14)
    assert sink["sql"].index("CURRENT_DATE") < sink["sql"].index("LIMIT")
    assert 14 in sink["params"] and sink["params"][-1] == 10


def test_both_clis_accept_days() -> None:
    from llm.gemini.meeting_transcript_policy import build_parser

    assert build_parser().parse_args(["--days", "14", "--newest", "10"]).days == 14
    assert build_parser().parse_args([]).days is None


def test_part2_only_keeps_only_reports_in_the_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from llm.gemini import meeting_transcript_policy as mtp

    paths = [tmp_path / f"{v}_x.json" for v in ("new1", "old1", "new2")]
    seen: dict[str, Any] = {}
    monkeypatch.setattr(mtp, "_video_id_from_analysis_path", lambda p: p.name.split("_")[0])
    monkeypatch.setattr(
        "llm.gemini.browser_policy_analysis.fetch_video_ids_within_days",
        lambda url, jid, days: {"new1", "new2"},
    )
    monkeypatch.setattr(mtp, "_database_url", lambda _u=None: "dsn")
    monkeypatch.setattr(mtp, "jurisdiction_root", lambda *a, **k: tmp_path)
    monkeypatch.setattr(
        "llm.gemini.transcript_cache_paths.iter_analysis_files", lambda *a, **k: list(paths)
    )
    monkeypatch.setattr(mtp, "report_path_for_analysis", lambda p: tmp_path / "none.md")
    monkeypatch.setattr(
        mtp, "run_part2_for_analysis_file", lambda p, a, k: seen.setdefault("done", []).append(p.name)
    )
    args = argparse.Namespace(
        jurisdiction_id="j1", output_dir=str(tmp_path), analysis_tier="light", video_id="",
        latest_only=False, force_reports=False, limit=1, days=14, database_url="",
        stop_on_error=False, state="AL", db_events=False,
    )
    monkeypatch.setattr(mtp, "_policy_state_code", lambda a: "AL")
    monkeypatch.setattr(mtp, "_db_events_enabled", lambda a: False)
    mtp.run_part2_only_batch(args, "key")
    # limit=1 still caps, and the out-of-window report is never picked
    assert seen["done"] == ["new1_x.json"]


# --- the preview ----------------------------------------------------------------------------------------------------


class _Plan:
    def __init__(self, st: str, jid: str) -> None:
        self.state_code, self.jurisdiction_id = st, jid


@pytest.fixture()
def preview_client(monkeypatch: pytest.MonkeyPatch):
    from api.auth import User, require_admin

    app = FastAPI()
    app.include_router(bj.router, prefix="/api")
    app.dependency_overrides[require_admin] = lambda: User(
        user_id=1, email="a@test.com", is_admin=True
    )

    class _C:
        def close(self) -> None:
            pass

    monkeypatch.setattr("api.batch_jobs.batch_job_db.get_db_connection", lambda: _C())
    monkeypatch.setattr(
        "api.batch_jobs.cohorts.resolve_launch_states", lambda c, s, **k: list(s) or ["AL", "GA"]
    )
    monkeypatch.setattr("core_lib.db.resolve_target_database_url", lambda *a, **k: "dsn")
    lp._CACHE.clear()
    yield TestClient(app), app
    lp._CACHE.clear()


def test_preview_groups_by_state_and_caps(preview_client, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _app = preview_client
    monkeypatch.setattr(
        "api.batch_jobs.batch_job_status.fetch_batch_plan_jurisdictions",
        lambda *a, **k: [_Plan("AL", "a1"), _Plan("AL", "a2"), _Plan("GA", "g1"), _Plan("GA", "g2")],
    )
    seen: dict[str, Any] = {}

    def fake_count(conn: Any, ids: Any, *, step: str, n: int, days: Any) -> dict[str, int]:
        seen.update(step=step, n=n, days=days)
        return {"a1": 10, "a2": 3, "g1": 7}  # g2 has none in the window

    monkeypatch.setattr(lp, "count_videos_per_jurisdiction", fake_count)
    r = client.get(
        "/api/batch-jobs/launch-preview",
        params={"step": "captions", "cohort": "all", "n": 10, "days": 14},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body == {
        "jurisdictions": 3,
        "videos": 20,
        "by_state": [
            {"state_code": "AL", "jurisdictions": 2, "videos": 13},
            {"state_code": "GA", "jurisdictions": 1, "videos": 7},
        ],
    }
    assert seen == {"step": "captions", "n": 10, "days": 14}


def test_preview_validates_params(preview_client) -> None:
    client, _app = preview_client
    assert client.get("/api/batch-jobs/launch-preview", params={"step": "nope"}).status_code == 400
    assert client.get("/api/batch-jobs/launch-preview", params={"cohort": "x"}).status_code == 400
    assert client.get("/api/batch-jobs/launch-preview", params={"days": 0}).status_code == 422
    assert client.get("/api/batch-jobs/launch-preview", params={"days": 366}).status_code == 422


def test_preview_is_admin_only() -> None:
    app = FastAPI()
    app.include_router(bj.router, prefix="/api")
    r = TestClient(app).get("/api/batch-jobs/launch-preview")
    assert r.status_code in (401, 403)


def test_count_sql_is_read_only_and_windowed() -> None:
    sql_c, sql_a = lp._catalog_sql(True), lp._analyze_sql(True)
    for sql in (sql_c, sql_a):
        assert "CURRENT_DATE" in sql and "LEAST(%(n)s" in sql
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER)\b", sql.upper())
    assert "CURRENT_DATE" not in lp._catalog_sql(False)
    assert "has_transcript IS TRUE" in sql_a
    assert json.dumps(sorted(lp.ANALYZE_LIKE_STEPS))
