"""Regression tests for Stop All clearing orphan running batch rows (#685)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pytest

from api.batch_jobs.batch_job_status import BatchJob, JurisdictionRun
from api.routes import batch_jobs as bj


def _run_with_client(coro_fn):
    from api.auth import require_admin
    from api.main import app

    app.dependency_overrides[require_admin] = lambda: None
    try:

        async def _inner():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                return await coro_fn(client)

        return asyncio.run(_inner())
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_stop_with_no_pids_cancels_orphan_running_batch_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/batch-jobs/launch/stop clears orphan DB rows and unblocks Run all (#685)."""
    orphan_running = {"count": 2}
    cancel_calls: list[dict[str, Any]] = []

    def _fake_cancel(*, reason: str = "", step: str | None = None, limit: int = 50) -> int:
        cancel_calls.append({"reason": reason, "step": step, "limit": limit})
        cancelled = orphan_running["count"]
        orphan_running["count"] = 0
        return cancelled

    monkeypatch.setattr(bj, "_launch_enabled", lambda: True)
    monkeypatch.setattr(bj, "_read_launches", list)
    monkeypatch.setattr(bj, "_write_launches", lambda _m: None)
    monkeypatch.setattr(bj, "_auto_resume_enabled", lambda: False)
    monkeypatch.setattr(
        bj, "_dashboard_runtime", lambda: (orphan_running["count"], "2026-12-05T00:00:00+00:00")
    )
    monkeypatch.setattr(
        bj,
        "_launch_operator_signals",
        lambda _f, _r, _s: {
            "warning": "",
            "vpn_down": False,
            "billing_exhausted": False,
            "inactive_seconds": None,
        },
    )
    monkeypatch.setattr("api.batch_jobs.batch_job_db.cancel_running_batches", _fake_cancel)

    async def _exercise(client: httpx.AsyncClient):
        before = await client.get("/api/batch-jobs/launch")
        stop = await client.post("/api/batch-jobs/launch/stop", json={})
        after = await client.get("/api/batch-jobs/launch")
        return before, stop, after

    before, stop, after = _run_with_client(_exercise)

    assert before.status_code == 200
    before_body = before.json()
    assert before_body["busy"] is True
    assert before_body["running"] == 2
    assert before_body["running_steps"] == []

    assert stop.status_code == 200
    stop_body = stop.json()
    assert stop_body["pids"] == []
    assert stop_body["steps"] == []
    assert "Cancelled 2 running batch row(s)" in stop_body["detail"]
    assert "no running launch found" not in stop_body["detail"].lower()
    assert len(cancel_calls) == 1
    assert cancel_calls[0]["step"] is None

    assert after.status_code == 200
    after_body = after.json()
    assert after_body["busy"] is False
    assert after_body["running"] == 0
    assert after_body["running_steps"] == []


def test_stop_reports_both_killed_pids_and_cancelled_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When both live launch PIDs and orphan DB rows exist, Stop reports both."""
    killed: list[int] = []
    written: list[list[dict[str, Any]]] = []
    launches = [
        {
            "pid": 42424,
            "step": "captions",
            "auto_resume": True,
            "stopped": False,
            "awaiting_vpn": False,
        }
    ]

    monkeypatch.setattr(bj, "_launch_enabled", lambda: True)
    monkeypatch.setattr(bj, "_read_launches", lambda: list(launches))
    monkeypatch.setattr(bj, "_write_launches", lambda rows: written.append(rows))
    monkeypatch.setattr(bj, "_pid_alive", lambda pid: pid == 42424)
    monkeypatch.setattr(bj, "_kill_launch", lambda m, sig=None: killed.append(int(m["pid"])))
    seen_steps: list[str | None] = []

    def _fake_cancel_step(*, reason: str = "", step: str | None = None, limit: int = 50) -> int:
        seen_steps.append(step)
        return 1

    monkeypatch.setattr("api.batch_jobs.batch_job_db.cancel_running_batches", _fake_cancel_step)

    async def _exercise(client: httpx.AsyncClient):
        return await client.post("/api/batch-jobs/launch/stop", json={"step": "captions"})

    res = _run_with_client(_exercise)
    assert res.status_code == 200
    body = res.json()
    assert killed == [42424]
    assert seen_steps == ["captions"]
    assert body["stopped"] == 1
    assert body["steps"] == ["captions"]
    assert body["pids"] == [42424]
    assert "Stopped 1 launch(es) (captions)" in body["detail"]
    assert "cancelled 1 running batch row(s)" in body["detail"]
    assert written[-1][0]["stopped"] is True
    assert written[-1][0]["auto_resume"] is False
    assert written[-1][0]["pid"] is None


def test_stop_tombstones_awaiting_vpn_launch_without_pid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An awaiting_vpn launch (pid=None) stopped with 0 DB rows reports queued stop, not 'No running launch'."""
    written: list[list[dict[str, Any]]] = []
    launches = [
        {
            "pid": None,
            "step": "discover",
            "auto_resume": True,
            "stopped": False,
            "awaiting_vpn": True,
        }
    ]

    monkeypatch.setattr(bj, "_launch_enabled", lambda: True)
    monkeypatch.setattr(bj, "_read_launches", lambda: list(launches))
    monkeypatch.setattr(bj, "_write_launches", lambda rows: written.append(rows))
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setattr(
        "api.batch_jobs.batch_job_db.cancel_running_batches",
        lambda *, reason="", step=None, limit=50: 0,
    )

    async def _exercise(client: httpx.AsyncClient):
        return await client.post("/api/batch-jobs/launch/stop", json={})

    res = _run_with_client(_exercise)
    assert res.status_code == 200
    body = res.json()
    assert body["stopped"] == 1
    assert body["steps"] == ["discover"]
    assert body["pids"] == []
    assert "queued launch(es) (discover)" in body["detail"]
    assert "No running launch found" not in body["detail"]
    assert written[-1][0]["awaiting_vpn"] is False
    assert written[-1][0]["auto_resume"] is False
    assert written[-1][0]["stopped"] is True


def test_stop_with_nothing_running_returns_no_running_launch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bj, "_launch_enabled", lambda: True)
    monkeypatch.setattr(bj, "_read_launches", list)
    monkeypatch.setattr(bj, "_write_launches", lambda _rows: None)
    monkeypatch.setattr(
        "api.batch_jobs.batch_job_db.cancel_running_batches",
        lambda *, reason="", step=None, limit=50: 0,
    )

    async def _exercise(client: httpx.AsyncClient):
        return await client.post("/api/batch-jobs/launch/stop", json={})

    res = _run_with_client(_exercise)
    assert res.status_code == 200
    body = res.json()
    assert body["stopped"] == 0
    assert body["steps"] == []
    assert body["pids"] == []
    assert body["detail"] == "No running launch found for any step."


def test_cancel_running_batches_filters_by_step_and_marks_jurisdictions_failed() -> None:
    """cancel_running_batches flips matching running rows to cancelled and leaves other steps untouched."""
    captions_job = BatchJob(
        batch_id="captions-orphan-1",
        step="captions",
        status="running",
        jurisdictions=[
            JurisdictionRun(
                jurisdiction_id="j1",
                jurisdiction_name="County A",
                state_code="AL",
                status="running",
                current_video_id="vid123",
                current_video_title="Board Meeting",
            ),
            JurisdictionRun(
                jurisdiction_id="j2",
                jurisdiction_name="County B",
                state_code="AL",
                status="completed",
            ),
        ],
    )
    catalog_job = BatchJob(
        batch_id="catalog-running-2",
        step="catalog",
        status="running",
        jurisdictions=[],
    )
    rows = [{"payload": captions_job.to_dict()}, {"payload": catalog_job.to_dict()}]

    with (
        patch("api.batch_jobs.batch_job_db._use_db", return_value=True),
        patch("api.batch_jobs.batch_job_db.get_db_connection") as get_conn,
        patch("api.batch_jobs.batch_job_db.ensure_batch_job_tables"),
        patch("api.batch_jobs.batch_job_status.persist_batch_job") as persist,
    ):
        conn = MagicMock()
        cur = MagicMock()
        cur.fetchall.return_value = rows
        conn.cursor.return_value.__enter__.return_value = cur
        get_conn.return_value.__enter__.return_value = conn

        from api.batch_jobs.batch_job_db import cancel_running_batches

        cancelled = cancel_running_batches(reason="operator Stop all", step="captions")

    assert cancelled == 1
    persist.assert_called_once()
    saved = persist.call_args[0][0]
    assert saved.batch_id == "captions-orphan-1"
    assert saved.status == "cancelled"
    assert saved.finished_at
    assert saved.config.get("stop_all_reason") == "operator Stop all"
    assert saved.jurisdictions[0].status == "failed"
    assert saved.jurisdictions[0].exit_code == -1
    assert saved.jurisdictions[0].current_video_id == ""
    assert saved.jurisdictions[1].status == "completed"
