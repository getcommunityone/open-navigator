"""A dead launch with no exit status is vanished, and drops say why (#3414)."""

from __future__ import annotations

from pathlib import Path

from loguru import logger

import api.routes.batch_jobs as bj


def _logs():
    lines: list[str] = []
    sink = logger.add(lambda msg: lines.append(str(msg).rstrip()), format="{message}")
    return lines, sink


def _discover_log(tmp_path: Path) -> Path:
    log_dir = tmp_path / "data" / "cache" / "batch_jobs"
    log_dir.mkdir(parents=True)
    log = log_dir / "launch_discover_20261212_085143.log"
    log.write_text(
        "[launch] 2026-12-12 08:51:43 step=discover resume=1 states=51 cohort=all\n"
        "2026-12-12 08:52:23.145 | INFO | Missing counties mappings in CA: 6\n",
        encoding="utf-8",
    )
    return log


def _meta(log: Path, **overrides: object) -> dict:
    meta = {
        "pid": 21511,
        "step": "discover",
        "exit_path": str(log.with_suffix(".exit")),
        "log": str(log),
        "auto_resume": True,
        "stopped": False,
        "resume_count": 1,
        "states": ["CA"],
        "cohort": "all",
        "n": 10,
        "parallel": 1,
        "started_at": "2026-12-12T13:51:43+00:00",
    }
    meta.update(overrides)
    return meta


def test_dead_pid_without_exit_is_vanished(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setenv("BATCH_JOBS_ALLOW_LAUNCH", "0")
    log = _discover_log(tmp_path)
    bj._write_launches([_meta(log)])

    resumed, _note = bj._maybe_auto_resume_launches("")

    assert resumed == []
    text = log.with_suffix(".exit").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "vanished"
    assert "process ended without an exit status" in text
    discover = next(r for r in bj._launch_step_statuses() if r.step == "discover")
    assert discover.state == "vanished"
    assert discover.ended_reason == "process ended without an exit status"
    assert "Missing counties mappings in CA: 6" in discover.last_line


def test_dropped_log_with_no_exit_file_still_reads_vanished(monkeypatch, tmp_path: Path) -> None:
    """The 12-hour case: launch.json no longer tracks the pid, and there is no .exit."""
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    _discover_log(tmp_path)
    bj._write_launches([])

    discover = next(r for r in bj._launch_step_statuses() if r.step == "discover")
    assert discover.state == "vanished"
    assert discover.ended_reason == "process ended without an exit status"


def test_live_pid_stays_running_and_writes_no_exit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: True)
    log = _discover_log(tmp_path)
    bj._write_launches([_meta(log)])

    discover = next(r for r in bj._launch_step_statuses() if r.step == "discover")
    assert discover.state == "running"
    assert discover.ended_reason == ""
    assert not log.with_suffix(".exit").is_file()


def test_clean_exit_is_exited_not_vanished(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    log = _discover_log(tmp_path)
    log.with_suffix(".exit").write_text("0\n", encoding="utf-8")
    bj._write_launches([])

    discover = next(r for r in bj._launch_step_statuses() if r.step == "discover")
    assert discover.state == "exited"
    assert discover.ended_reason == "finished"


def test_drop_logs_stopped_by_the_owner(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setattr(bj, "_vpn_tunnel_up_for_resume", lambda: True)
    monkeypatch.setenv("BATCH_JOBS_ALLOW_LAUNCH", "1")
    monkeypatch.setenv("BATCH_JOBS_AUTO_RESUME", "1")
    log = _discover_log(tmp_path)
    log.with_suffix(".exit").write_text("143\n", encoding="utf-8")
    bj._write_launches([_meta(log, stopped=True, auto_resume=False)])
    lines, sink = _logs()
    try:
        resumed, _note = bj._maybe_auto_resume_launches("")
    finally:
        logger.remove(sink)

    assert resumed == []
    assert bj._read_launches() == []
    assert any("reason=stopped by the owner" in line for line in lines)


def test_drop_logs_resume_limit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setattr(bj, "_vpn_tunnel_up_for_resume", lambda: True)
    monkeypatch.setenv("BATCH_JOBS_ALLOW_LAUNCH", "1")
    monkeypatch.setenv("BATCH_JOBS_AUTO_RESUME", "1")
    log = _discover_log(tmp_path)
    log.with_suffix(".exit").write_text("1\n", encoding="utf-8")
    bj._write_launches([_meta(log, auto_resume=False, stopped=False, resume_count=5)])
    lines, sink = _logs()
    try:
        bj._maybe_auto_resume_launches("")
    finally:
        logger.remove(sink)

    assert any("reason=resume limit" in line for line in lines)
    assert bj._read_launches() == []


def test_drop_logs_process_gone_on_clean_finish(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setattr(bj, "_vpn_tunnel_up_for_resume", lambda: True)
    monkeypatch.setenv("BATCH_JOBS_ALLOW_LAUNCH", "1")
    monkeypatch.setenv("BATCH_JOBS_AUTO_RESUME", "1")
    log = _discover_log(tmp_path)
    log.with_suffix(".exit").write_text("0\n", encoding="utf-8")
    bj._write_launches([_meta(log)])
    lines, sink = _logs()
    try:
        resumed, _note = bj._maybe_auto_resume_launches("")
    finally:
        logger.remove(sink)

    assert resumed == []
    assert any("reason=process gone" in line for line in lines)


def test_forget_dead_without_exit_writes_marker_and_logs_process_gone(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    log = _discover_log(tmp_path)
    lines, sink = _logs()
    try:
        bj._forget_dead_launch(_meta(log))
    finally:
        logger.remove(sink)

    text = log.with_suffix(".exit").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "vanished"
    assert any("reason=process gone" in line for line in lines)


def test_spawn_wrapper_records_exit_if_the_shell_is_signalled(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    seen: dict[str, str] = {}

    def fake_popen(argv, **_kwargs):
        seen["cmd"] = argv[-1]
        return type("P", (), {"pid": 7})()

    monkeypatch.setattr(bj.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(
        bj,
        "_build_launch_argv",
        lambda step, **_kw: (["true"], {"PATH": "/usr/bin:/bin"}),
    )
    meta = bj._spawn_launch(
        "discover", states=["AL"], cohort="priority", n=1, parallel=1
    )
    assert "trap" in seen["cmd"]
    assert str(meta["exit_path"]) in seen["cmd"]
