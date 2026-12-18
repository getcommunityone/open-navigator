"""Refresh public data sources from the batch-jobs page (#1623).

GET lists each registered source with its bronze row counts and load dates (#4089); POST previews (dry run) or launches a detached refresh
via ``python -m ingestion.sources.run_refresh``. Every gate is enforced here, server side (api/batch_jobs/source_refresh.py).
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from pydantic import BaseModel, Field

from api.auth import require_admin
from ingestion.sources.registry import NO_LOADED_COLUMN, load_registry, schedule_enabled_keys

_SR = Path(__file__).resolve().parents[1] / "batch_jobs" / "source_refresh.py"
_spec = importlib.util.spec_from_file_location("api_batch_jobs_source_refresh", _SR)
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)
_ts_spec = importlib.util.spec_from_file_location("api_batch_jobs_source_table_stats", _SR.with_name("source_table_stats.py"))
ts = importlib.util.module_from_spec(_ts_spec)
_ts_spec.loader.exec_module(ts)

router = APIRouter(prefix="/batch-jobs/sources", tags=["batch-jobs"], dependencies=[Depends(require_admin)])


class SourceRow(BaseModel):
    key: str
    label: str
    cost_class: str
    docs_url: str = ""
    bronze_tables: List[str]
    rows: Dict[str, Optional[int]]
    # #4089: the newest load date in each table (YYYY-MM-DD); null when the table is missing or doesn't record one.
    loaded: Dict[str, Optional[str]] = Field(default_factory=dict)
    # #4089: false for a source that is only listed (no load command), so it can't be previewed or launched.
    refreshable: bool = True
    last_refresh_at: Optional[str] = None
    last_state: Optional[str] = None
    running: bool = False
    blocked_reason: Optional[str] = None
    # #2183: for openstates_monthly, the month of the OpenStates dump in use (from the database name); null otherwise.
    dump_month: Optional[str] = None
    # #2183: the source's schedule from the registry ("monthly_first" or null) and whether SOURCES_SCHEDULE_ENABLED
    # turns it on. Off by default; python -m ingestion.sources.scheduled runs it.
    schedule: Optional[str] = None
    schedule_enabled: bool = False


class SourcesResponse(BaseModel):
    sources: List[SourceRow] = Field(default_factory=list)
    disk_free_gb: Optional[float] = None
    launch_enabled: bool = False
    # #4089: some tables changed and are being read again; ask again shortly for the new counts and dates.
    pending: bool = False


class RefreshResponse(BaseModel):
    job_id: Optional[str] = None
    dry_run: bool
    commands: List[List[str]]
    started: bool = False


def _status_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "cache" / "batch_jobs" / "sources"


def _table_stats(reg) -> Tuple[Dict[str, dict], bool]:
    """Row count and newest load date per bronze table; both None when the table or the warehouse is missing."""
    # never the Neon-preferring resolver: counts must describe the local warehouse
    wanted: Dict[str, str] = {}
    for s in reg.values():  # two sources may share a table (openstates, openstates_monthly): it is read once
        column = "" if s.loaded_column == NO_LOADED_COLUMN else s.loaded_column
        for t in s.bronze_tables:
            wanted[t] = wanted.get(t) or column
    return ts.table_stats(wanted, sr.local_dsn(os.environ), _status_dir().parent / "source_table_stats.json")


def _latest(key: str) -> Optional[dict]:
    """Newest status file whose stored ``key`` is exactly ``key`` (the glob alone also matches ``{key}_x``)."""
    d = _status_dir()
    files = sorted(d.glob(f"src_{key}_*.json")) if d.exists() else []
    for f in reversed(files):
        try:
            st = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(st, dict) and st.get("key") == key:
            return st
    return None


def _pid_alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        # Our own child that exited is a zombie (kill(pid, 0) still succeeds): reap it and report it dead.
        done, _ = os.waitpid(pid, os.WNOHANG)
        return done == 0
    except ChildProcessError:
        pass  # not our child (e.g. API restarted): fall back to the liveness probe
    except OSError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    except OSError:
        return False
    return True


def _is_running(st: Optional[dict]) -> bool:
    """A state=running file only counts while its process is alive; a crashed child never blocks launches forever."""
    return bool(st) and st.get("state") == "running" and _pid_alive(st.get("pid"))


def _running_key() -> Optional[str]:
    for key in load_registry():
        if _is_running(_latest(key)):
            return key
    return None


@router.get("", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    reg = load_registry()
    free = sr.windows_free_gb()
    running = _running_key()
    dsn = sr.local_dsn(os.environ)
    enabled = sr.launch_enabled()
    scheduled_on = schedule_enabled_keys(os.environ)
    stats, pending = _table_stats(reg)
    rows = []
    for s in reg.values():
        st = _latest(s.key) or {}
        running_now = _is_running(st)
        state = st.get("state")
        if state == "running" and not running_now:
            state = "interrupted"  # the process died without writing a final state
        rows.append(SourceRow(
            key=s.key, label=s.label, cost_class=s.cost_class, docs_url=s.docs_url,
            bronze_tables=list(s.bronze_tables), refreshable=s.refreshable,
            rows={t: stats[t]["rows"] for t in s.bronze_tables},
            loaded={t: None if s.loaded_column == NO_LOADED_COLUMN else stats[t]["loaded"] for t in s.bronze_tables},
            last_refresh_at=st.get("finished_at") or st.get("started_at"), last_state=state,
            running=running_now,
            blocked_reason=sr.blocked_reason(s, enabled=enabled, free_gb=free, running_key=running, dsn=dsn),
            dump_month=sr.openstates_dump_month(os.environ) if s.key == "openstates_monthly" else None,
            schedule=s.schedule or None,
            schedule_enabled=bool(s.schedule) and s.key in scheduled_on,
        ))
    return SourcesResponse(sources=rows, disk_free_gb=None if free is None else round(free, 1), launch_enabled=enabled,
                           pending=pending)


@router.post("/{key}/refresh", response_model=RefreshResponse)
def refresh_source(key: str, dry_run: bool = Query(True)) -> RefreshResponse:
    reg = load_registry()
    src = reg.get(key)
    if src is None:
        raise HTTPException(status_code=404, detail=f"unknown source {key!r}")
    # From here on use the registry's own key, never the path string (#2144, CodeQL #29).
    key = src.key
    if not src.refreshable:  # nothing to preview or launch (#4089)
        raise HTTPException(status_code=409, detail=sr.blocked_reason(src, enabled=True, free_gb=None, running_key=None, dsn=None))
    cmds = sr.commands(src, sys.executable)
    if dry_run:
        return RefreshResponse(dry_run=True, commands=cmds)
    dsn = sr.local_dsn(os.environ)
    reason = sr.blocked_reason(src, enabled=sr.launch_enabled(), free_gb=sr.windows_free_gb(),
                               running_key=_running_key(), dsn=dsn)
    if reason:
        raise HTTPException(status_code=409, detail=reason)
    d = _status_dir()
    d.mkdir(parents=True, exist_ok=True)
    job_id = f"src_{key}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    # Mark running before the child boots so a second click is refused immediately.
    (d / f"{job_id}.json").write_text(json.dumps({"job_id": job_id, "key": key, "state": "running",
                                                  "pid": os.getpid(),  # API pid until the child's pid is known
                                                  "started_at": datetime.now(timezone.utc).isoformat()}))
    argv = [sys.executable, "-m", "ingestion.sources.run_refresh", "--key", key, "--job-id", job_id, "--status-dir", str(d)]
    status_file = d / f"{job_id}.json"
    try:
        with open(d / f"{job_id}.boot.log", "ab") as logf:
            proc = subprocess.Popen(argv, cwd=str(Path(__file__).resolve().parents[2]), env=sr.local_env(os.environ, dsn),
                                    stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    except Exception as exc:  # noqa: BLE001 - never leave a phantom "running" file behind
        status_file.write_text(json.dumps({"job_id": job_id, "key": key, "state": "failed", "error": str(exc),
                                           "finished_at": datetime.now(timezone.utc).isoformat()}))
        logger.error("source refresh {} failed to launch: {}", job_id, exc)
        raise HTTPException(status_code=500, detail=f"failed to launch refresh: {exc}")
    try:
        st = json.loads(status_file.read_text())
        if st.get("state") == "running":  # don't clobber a state the child already wrote
            st["pid"] = proc.pid
            tmp = status_file.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(st))
            tmp.replace(status_file)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("could not record pid for {}: {}", job_id, exc)
    logger.info("launched source refresh {} ({})", job_id, key)
    return RefreshResponse(job_id=job_id, dry_run=False, commands=cmds, started=True)
