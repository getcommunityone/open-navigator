"""Refresh public data sources from the batch-jobs page (#1623).

GET lists each registered source with live bronze row counts; POST previews (dry run) or launches a detached refresh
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
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from pydantic import BaseModel, Field

from api.auth import require_admin
from ingestion.sources.registry import load_registry

_SR = Path(__file__).resolve().parents[1] / "batch_jobs" / "source_refresh.py"
_spec = importlib.util.spec_from_file_location("api_batch_jobs_source_refresh", _SR)
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)

router = APIRouter(prefix="/batch-jobs/sources", tags=["batch-jobs"], dependencies=[Depends(require_admin)])


class SourceRow(BaseModel):
    key: str
    label: str
    cost_class: str
    docs_url: str = ""
    bronze_tables: List[str]
    rows: Dict[str, Optional[int]]
    last_refresh_at: Optional[str] = None
    last_state: Optional[str] = None
    running: bool = False
    blocked_reason: Optional[str] = None


class SourcesResponse(BaseModel):
    sources: List[SourceRow] = Field(default_factory=list)
    disk_free_gb: Optional[float] = None
    launch_enabled: bool = False


class RefreshResponse(BaseModel):
    job_id: Optional[str] = None
    dry_run: bool
    commands: List[List[str]]
    started: bool = False
    refused_reason: Optional[str] = None


def _status_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "cache" / "batch_jobs" / "sources"


def _row_counts(tables: List[str]) -> Dict[str, Optional[int]]:
    """Live count(*) per bronze table; None when the table is missing or the warehouse is unreachable."""
    from api.batch_jobs.batch_job_db import get_db_connection

    out: Dict[str, Optional[int]] = {t: None for t in tables}
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            for t in tables:
                cur.execute("SELECT to_regclass(%s)", [f"bronze.{t}"])
                if cur.fetchone()[0] is None:
                    continue
                cur.execute(f'SELECT count(*) FROM bronze."{t}"')  # t comes from the registry, never the request
                out[t] = int(cur.fetchone()[0])
    except Exception as exc:  # noqa: BLE001 - counts degrade to null, never invented
        logger.warning("source row counts unavailable: {}", exc)
    return out


def _latest(key: str) -> Optional[dict]:
    d = _status_dir()
    files = sorted(d.glob(f"src_{key}_*.json")) if d.exists() else []
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _running_key() -> Optional[str]:
    for key in load_registry():
        st = _latest(key)
        if st and st.get("state") == "running":
            return key
    return None


@router.get("", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    reg = load_registry()
    free = sr.windows_free_gb()
    running = _running_key()
    dsn = sr.local_dsn(os.environ)
    enabled = sr.launch_enabled()
    rows = []
    for s in reg.values():
        st = _latest(s.key) or {}
        rows.append(SourceRow(
            key=s.key, label=s.label, cost_class=s.cost_class, docs_url=s.docs_url,
            bronze_tables=list(s.bronze_tables), rows=_row_counts(list(s.bronze_tables)),
            last_refresh_at=st.get("finished_at"), last_state=st.get("state"),
            running=st.get("state") == "running",
            blocked_reason=sr.blocked_reason(s, enabled=enabled, free_gb=free, running_key=running, dsn=dsn),
        ))
    return SourcesResponse(sources=rows, disk_free_gb=None if free is None else round(free, 1), launch_enabled=enabled)


@router.post("/{key}/refresh", response_model=RefreshResponse)
def refresh_source(key: str, dry_run: bool = Query(True)) -> RefreshResponse:
    reg = load_registry()
    src = reg.get(key)
    if src is None:
        raise HTTPException(status_code=404, detail=f"unknown source {key!r}")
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
                                                  "started_at": datetime.now(timezone.utc).isoformat()}))
    argv = [sys.executable, "-m", "ingestion.sources.run_refresh", "--key", key, "--job-id", job_id, "--status-dir", str(d)]
    with open(d / f"{job_id}.boot.log", "ab") as logf:
        subprocess.Popen(argv, cwd=str(Path(__file__).resolve().parents[2]), env=sr.local_env(os.environ, dsn),
                         stdout=logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    logger.info("launched source refresh {} ({})", job_id, key)
    return RefreshResponse(job_id=job_id, dry_run=False, commands=cmds, started=True)
