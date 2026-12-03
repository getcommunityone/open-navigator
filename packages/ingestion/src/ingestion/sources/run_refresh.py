"""Run one data-source refresh: download, then load (#1623).

Launched detached by api/routes/batch_job_sources.py with the environment already forced to the local warehouse.
Stops at the first failing command. Never runs dbt.

    python -m ingestion.sources.run_refresh --key localview --job-id src_localview_20261202 --status-dir data/cache/batch_jobs/sources
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.sources.registry import load_registry


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write(status_dir: Path, st: dict) -> None:
    p = status_dir / f"{st['job_id']}.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, indent=2))
    tmp.replace(p)


def run(cmds, *, job_id, key, status_dir: Path, dry_run: bool, runner=subprocess.run) -> dict:
    status_dir.mkdir(parents=True, exist_ok=True)
    log = status_dir / f"{job_id}.log"
    st = {"job_id": job_id, "key": key, "state": "dry_run" if dry_run else "running", "step": None, "exit_code": None,
          "pid": os.getpid(), "started_at": _now(), "finished_at": None, "commands": cmds, "log": str(log)}
    _write(status_dir, st)
    if dry_run:
        st["finished_at"] = _now()
        _write(status_dir, st)
        return st
    try:
        with log.open("ab") as fh:
            for i, cmd in enumerate(cmds):
                st["step"] = i
                _write(status_dir, st)
                logger.info("{} step {}: {}", job_id, i, " ".join(cmd))
                rc = runner(cmd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL).returncode
                st["exit_code"] = rc
                if rc != 0:
                    st["state"] = "failed"
                    break
            else:
                st["state"] = "ok"
    except Exception as exc:  # noqa: BLE001 - record the failure, then surface it
        st["state"] = "failed"
        st["error"] = f"{type(exc).__name__}: {exc}"
        st["finished_at"] = _now()
        _write(status_dir, st)
        raise
    st["finished_at"] = _now()
    _write(status_dir, st)
    return st


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--key", required=True)
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--status-dir", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    src = load_registry()[a.key]
    cmds = [[sys.executable, *c] for c in (src.download_cmd, src.load_cmd) if c]
    st = run(cmds, job_id=a.job_id, key=a.key, status_dir=a.status_dir, dry_run=a.dry_run)
    return 0 if st["state"] in ("ok", "dry_run") else 1


if __name__ == "__main__":
    raise SystemExit(main())
