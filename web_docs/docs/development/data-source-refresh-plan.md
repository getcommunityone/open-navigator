---
title: Data source refresh (implementation plan)
description: Task-by-task plan for #1623, refreshing public data sources from the batch-jobs page.
---

# Data source refresh — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Operators can preview and launch a re-download + reload of a public data source (TPC, LocalView, OpenStates
load) from `/admin/batch-jobs`, with the server refusing unsafe launches.

**Architecture:** A YAML registry in `packages/ingestion` describes each source. A pure gate module decides whether a
launch is allowed and builds the commands with the warehouse forced to the local database. A small runner CLI executes
download then load and writes a status JSON. A new FastAPI router lists sources (live bronze row counts) and launches the
runner detached, modelled on `api/routes/deployments.py`. A React panel on the batch-jobs page renders the rows.

**Tech Stack:** Python 3.12, FastAPI, psycopg2, httpx, PyYAML 6, loguru; React + TypeScript + Tailwind; pytest; vitest.

Spec: [data-source-refresh.md](./data-source-refresh.md) · Issue: #1623 · Branch: `feat/1623-data-source-refresh`

## Global Constraints

- `SOURCES_ALLOW_LAUNCH` gates real launches; default **off** (`1`, `true`, `yes`, `on` enable it).
- `SOURCES_MIN_FREE_GB` default **30**; a launch needs `SOURCES_MIN_FREE_GB + expected_gb` free on `/mnt/c`.
- `cost_class` ∈ `free`, `needs_vpn`, `needs_key`, `billed`; `billed` is never launchable.
- Every command's env sets `NEON_DATABASE_URL_DEV`, `NEON_DATABASE_URL`, `NEON_DATABASE_URL_PROD`, `DATABASE_URL` to
  `OPEN_NAVIGATOR_DATABASE_URL`. Refuse to launch when `OPEN_NAVIGATOR_DATABASE_URL` is unset or not localhost.
- A refresh never runs dbt.
- **No test connects to a real database, sets `TEST_PG_DSN`, or starts a real subprocess or network call** (#1607).
- New Python lives in `packages/` or `api/`; nothing new in `scripts/` (CLAUDE.md).
- No fabricated numbers: unknown row counts are `null` and render as `—`.
- Conventional Commits; co-author trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Source registry

**Files:**
- Create: `packages/ingestion/src/ingestion/sources/__init__.py` (empty)
- Create: `packages/ingestion/src/ingestion/sources/registry.yaml`
- Create: `packages/ingestion/src/ingestion/sources/registry.py`
- Test: `packages/ingestion/tests/test_source_registry.py`
- Modify: `web_docs/docs/development/data-source-refresh.md` (LocalView: new Dataverse downloader, no legacy port)

**Interfaces:**
- Produces: `Source` (frozen dataclass: `key: str, label: str, bronze_tables: tuple[str, ...], download_cmd: tuple[str, ...],
  load_cmd: tuple[str, ...], cost_class: str, expected_gb: float, docs_url: str`), `COST_CLASSES: tuple[str, ...]`,
  `load_registry(path: Path | None = None) -> dict[str, Source]` (raises `ValueError` on any invalid entry).

- [ ] **Step 1: Write the failing test**

```python
"""#1623: the data-source registry parses and every entry is valid."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ingestion.sources.registry import COST_CLASSES, load_registry


def test_registry_loads_the_three_initial_sources():
    reg = load_registry()
    assert set(reg) == {"tpc", "localview", "openstates"}
    for s in reg.values():
        assert s.cost_class in COST_CLASSES
        assert s.bronze_tables and all(t.startswith("bronze_") for t in s.bronze_tables)
        assert s.load_cmd and s.load_cmd[0] == "-m"
        assert s.expected_gb >= 0


def test_every_command_module_exists():
    for s in load_registry().values():
        for cmd in (s.download_cmd, s.load_cmd):
            if cmd:
                assert importlib.util.find_spec(cmd[1]) is not None, cmd[1]


@pytest.mark.parametrize(
    "body,msg",
    [
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n"
         "- {key: a, label: B, bronze_tables: [bronze_y], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n", "duplicate"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: cheap, expected_gb: 1, docs_url: u}\n", "cost_class"),
        ("- {key: a, label: A, bronze_tables: [], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n", "bronze_tables"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [python, x.py], cost_class: free, expected_gb: 1, docs_url: u}\n", "-m"),
    ],
)
def test_invalid_entries_are_rejected(tmp_path: Path, body: str, msg: str):
    p = tmp_path / "r.yaml"
    p.write_text(body)
    with pytest.raises(ValueError, match=msg):
        load_registry(p)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/developer/projects/on-1623 && /home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_source_registry.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'ingestion.sources'`

- [ ] **Step 3: Write the registry and loader**

`registry.yaml`:

```yaml
# Data sources the batch-jobs page can refresh (#1623). Commands are argv after the python executable.
- key: tpc
  label: TPC Government Finance Database
  bronze_tables: [bronze_jurisdiction_tpc]
  download_cmd: []                       # the load fetches itself
  load_cmd: [-m, ingestion.tpc.finance, --fetch]
  cost_class: free
  expected_gb: 2
  docs_url: https://state-local-finance-data.taxpolicycenter.org/
- key: localview
  label: LocalView meetings (Harvard Dataverse)
  bronze_tables: [bronze_events_localview]
  download_cmd: [-m, ingestion.localview.download]
  load_cmd: [-m, ingestion.localview.events]
  cost_class: free
  expected_gb: 3
  docs_url: https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/NJTBEM
- key: openstates
  label: OpenStates bills and officials (load from local openstates DB)
  bronze_tables: [bronze_bills_openstates, bronze_officials_openstates]
  download_cmd: []                       # refreshing the openstates DB itself is #1624
  load_cmd: [-m, ingestion.openstates.bills]
  cost_class: free
  expected_gb: 4
  docs_url: https://open.pluralpolicy.com/data/
```

`registry.py`:

```python
"""Data sources the batch-jobs page can refresh (#1623).

The YAML next to this file is the single place to add a source. ``load_registry`` validates every entry and raises
``ValueError`` naming the problem, so a bad edit fails at import time in tests, not at launch.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

COST_CLASSES: tuple[str, ...] = ("free", "needs_vpn", "needs_key", "billed")
_DEFAULT = Path(__file__).with_name("registry.yaml")


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    bronze_tables: tuple[str, ...]
    download_cmd: tuple[str, ...]
    load_cmd: tuple[str, ...]
    cost_class: str
    expected_gb: float
    docs_url: str


def _cmd(entry: dict, field: str, key: str) -> tuple[str, ...]:
    cmd = tuple(str(x) for x in (entry.get(field) or []))
    if cmd and (len(cmd) < 2 or cmd[0] != "-m"):
        raise ValueError(f"{key}: {field} must start with -m <module>")
    return cmd


def load_registry(path: Path | None = None) -> dict[str, Source]:
    raw = yaml.safe_load((path or _DEFAULT).read_text()) or []
    out: dict[str, Source] = {}
    for e in raw:
        key = str(e.get("key") or "").strip()
        if not key:
            raise ValueError("entry without key")
        if key in out:
            raise ValueError(f"duplicate key {key!r}")
        tables = tuple(str(t) for t in (e.get("bronze_tables") or []))
        if not tables or not all(t.startswith("bronze_") for t in tables):
            raise ValueError(f"{key}: bronze_tables must list bronze_* tables")
        cost = str(e.get("cost_class") or "")
        if cost not in COST_CLASSES:
            raise ValueError(f"{key}: cost_class {cost!r} not in {COST_CLASSES}")
        load = _cmd(e, "load_cmd", key)
        if not load:
            raise ValueError(f"{key}: load_cmd must start with -m <module>")
        out[key] = Source(
            key=key,
            label=str(e.get("label") or key),
            bronze_tables=tables,
            download_cmd=_cmd(e, "download_cmd", key),
            load_cmd=load,
            cost_class=cost,
            expected_gb=float(e.get("expected_gb") or 0),
            docs_url=str(e.get("docs_url") or ""),
        )
    return out
```

Note: `test_every_command_module_exists` fails for `ingestion.localview.download` until Task 5; mark it
`@pytest.mark.xfail(reason="localview downloader lands in Task 5", strict=False)` now and remove the mark in Task 5.

In the spec, replace "It is a port of the legacy downloader in `scripts/datasources/localview/` into `packages/`
(CLAUDE.md: `scripts/` is frozen)." with "There is no automated downloader today (the legacy `scripts/` code only prints
download instructions), so this is new code in `packages/`."

- [ ] **Step 4: Run tests to verify they pass**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_source_registry.py -v`
Expected: all PASS (the module-exists test XFAIL)

- [ ] **Step 5: Commit**

```bash
git add packages/ingestion/src/ingestion/sources packages/ingestion/tests/test_source_registry.py web_docs/docs/development/data-source-refresh.md
git commit -m "feat(ingestion): data-source registry for batch-jobs refresh

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Launch gates and command building

**Files:**
- Create: `api/batch_jobs/source_refresh.py`
- Test: `tests/test_source_refresh_gates_1623.py`

**Interfaces:**
- Consumes: `Source` from Task 1.
- Produces:
  - `launch_enabled() -> bool` (reads `SOURCES_ALLOW_LAUNCH`)
  - `min_free_gb() -> float` (reads `SOURCES_MIN_FREE_GB`, default 30)
  - `windows_free_gb(path: str = "/mnt/c") -> float | None` (None when the path is missing)
  - `local_dsn(env: Mapping[str, str]) -> str | None` (the `OPEN_NAVIGATOR_DATABASE_URL` when it points at localhost/127.0.0.1, else None)
  - `blocked_reason(src: Source, *, enabled: bool, free_gb: float | None, running_key: str | None, dsn: str | None) -> str | None`
  - `local_env(base: Mapping[str, str], dsn: str) -> dict[str, str]`
  - `commands(src: Source, python: str) -> list[list[str]]`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest tests/test_source_refresh_gates_1623.py -v`
Expected: FAIL (`FileNotFoundError` / no such file `source_refresh.py`)

- [ ] **Step 3: Implement**

```python
"""Launch gates and command building for data-source refresh (#1623).

Pure functions: no database, no subprocess. The route (api/routes/batch_job_sources.py) feeds them live values.
"""
from __future__ import annotations

import os
import shutil
from typing import Mapping, Optional
from urllib.parse import urlparse

_DB_VARS = ("NEON_DATABASE_URL_DEV", "NEON_DATABASE_URL", "NEON_DATABASE_URL_PROD", "DATABASE_URL")
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def launch_enabled() -> bool:
    return os.getenv("SOURCES_ALLOW_LAUNCH", "").strip().lower() in ("1", "true", "yes", "on")


def min_free_gb() -> float:
    try:
        return float(os.getenv("SOURCES_MIN_FREE_GB", "30"))
    except ValueError:
        return 30.0


def windows_free_gb(path: str = "/mnt/c") -> Optional[float]:
    """Free GB on the Windows drive that holds WSL's disk; Linux df is not the measure (see the spec)."""
    try:
        return shutil.disk_usage(path).free / 1024**3
    except OSError:
        return None


def local_dsn(env: Mapping[str, str]) -> Optional[str]:
    dsn = (env.get("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    return dsn if dsn and urlparse(dsn).hostname in _LOCAL_HOSTS else None


def blocked_reason(src, *, enabled: bool, free_gb: Optional[float], running_key: Optional[str],
                   dsn: Optional[str]) -> Optional[str]:
    if src.cost_class == "billed":
        return "billed source: never launched from the page"
    if not enabled:
        return "launches are off (set SOURCES_ALLOW_LAUNCH=1)"
    if dsn is None:
        return "OPEN_NAVIGATOR_DATABASE_URL is not the local warehouse"
    need = min_free_gb() + src.expected_gb
    if free_gb is None or free_gb < need:
        have = "unknown" if free_gb is None else f"{free_gb:.0f} GB"
        return f"needs {need:.0f} GB free on C:, has {have}"
    if running_key:
        return f"{running_key} refresh already running"
    return None


def local_env(base: Mapping[str, str], dsn: str) -> dict[str, str]:
    env = dict(base)
    for k in _DB_VARS:
        env[k] = dsn
    env["OPEN_NAVIGATOR_DATABASE_URL"] = dsn
    return env


def commands(src, python: str) -> list[list[str]]:
    return [[python, *c] for c in (src.download_cmd, src.load_cmd) if c]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest tests/test_source_refresh_gates_1623.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add api/batch_jobs/source_refresh.py tests/test_source_refresh_gates_1623.py
git commit -m "feat(batch-jobs): launch gates for data-source refresh

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Refresh runner CLI

**Files:**
- Create: `packages/ingestion/src/ingestion/sources/run_refresh.py`
- Test: `packages/ingestion/tests/test_run_refresh.py`

**Interfaces:**
- Consumes: `load_registry`, `Source` (Task 1).
- Produces: CLI `python -m ingestion.sources.run_refresh --key K --job-id J --status-dir D [--dry-run]`; function
  `run(cmds: list[list[str]], *, job_id: str, key: str, status_dir: Path, dry_run: bool, runner=subprocess.run) -> dict`.
  Status file `<status_dir>/<job_id>.json` with `job_id, key, state (running|ok|failed|dry_run), step, exit_code,
  started_at, finished_at, commands, log`. Log file `<status_dir>/<job_id>.log`.

- [ ] **Step 1: Write the failing test**

```python
"""#1623: the runner runs download then load, stops on the first failure, and records status."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from ingestion.sources.run_refresh import run


def fake_runner(codes):
    calls = []

    def _run(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=codes[len(calls) - 1])

    return _run, calls


def test_runs_each_command_and_records_ok(tmp_path: Path):
    r, calls = fake_runner([0, 0])
    st = run([["py", "-m", "a"], ["py", "-m", "b"]], job_id="j1", key="lv", status_dir=tmp_path, dry_run=False, runner=r)
    assert calls == [["py", "-m", "a"], ["py", "-m", "b"]]
    assert st["state"] == "ok"
    assert json.loads((tmp_path / "j1.json").read_text())["state"] == "ok"


def test_stops_before_load_when_download_fails(tmp_path: Path):
    r, calls = fake_runner([3, 0])
    st = run([["py", "-m", "a"], ["py", "-m", "b"]], job_id="j2", key="lv", status_dir=tmp_path, dry_run=False, runner=r)
    assert calls == [["py", "-m", "a"]]
    assert st["state"] == "failed" and st["step"] == 0 and st["exit_code"] == 3


def test_dry_run_runs_nothing(tmp_path: Path):
    r, calls = fake_runner([0])
    st = run([["py", "-m", "a"]], job_id="j3", key="lv", status_dir=tmp_path, dry_run=True, runner=r)
    assert calls == [] and st["state"] == "dry_run" and st["commands"] == [["py", "-m", "a"]]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_run_refresh.py -v`
Expected: FAIL (`ModuleNotFoundError: ingestion.sources.run_refresh`)

- [ ] **Step 3: Implement**

```python
"""Run one data-source refresh: download, then load (#1623).

Launched detached by api/routes/batch_job_sources.py with the environment already forced to the local warehouse.
Stops at the first failing command. Never runs dbt.

    python -m ingestion.sources.run_refresh --key localview --job-id src_localview_20261202 --status-dir data/cache/batch_jobs/sources
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from loguru import logger

from ingestion.sources.registry import load_registry


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write(status_dir: Path, st: dict) -> None:
    p = status_dir / f"{st['job_id']}.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, indent=2))
    tmp.replace(p)


def run(cmds, *, job_id, key, status_dir: Path, dry_run: bool, runner=subprocess.run) -> dict:
    status_dir.mkdir(parents=True, exist_ok=True)
    log = status_dir / f"{job_id}.log"
    st = {"job_id": job_id, "key": key, "state": "dry_run" if dry_run else "running", "step": None, "exit_code": None,
          "started_at": _now(), "finished_at": None, "commands": cmds, "log": str(log)}
    _write(status_dir, st)
    if dry_run:
        st["finished_at"] = _now()
        _write(status_dir, st)
        return st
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_run_refresh.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add packages/ingestion/src/ingestion/sources/run_refresh.py packages/ingestion/tests/test_run_refresh.py
git commit -m "feat(ingestion): runner for a data-source refresh (download then load)

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: API routes

**Files:**
- Create: `api/routes/batch_job_sources.py`
- Modify: `api/main.py` (import beside `batch_jobs_routes` at line ~351; `app.include_router(batch_job_sources_routes.router, prefix="/api")` beside line ~412)
- Test: `tests/test_batch_job_sources_1623.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces:
  - `GET /api/batch-jobs/sources` → `SourcesResponse {sources: [SourceRow], disk_free_gb: float | null, launch_enabled: bool}`;
    `SourceRow {key, label, cost_class, docs_url, bronze_tables: list[str], rows: dict[str, int | null],
    last_refresh_at: str | null, last_state: str | null, running: bool, blocked_reason: str | null}`.
  - `POST /api/batch-jobs/sources/{key}/refresh?dry_run=true` → `RefreshResponse {job_id: str | null, dry_run: bool,
    commands: list[list[str]], started: bool, refused_reason: str | null}`; HTTP 409 with `{"detail": reason}` when refused;
    404 for an unknown key. Admin only (router dependency `require_admin`).
  - Module helpers patched in tests: `_status_dir() -> Path`, `_row_counts(tables) -> dict[str, int | None]`,
    `subprocess.Popen`.

- [ ] **Step 1: Write the failing test**

```python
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
    monkeypatch.setattr(m, "_row_counts", lambda tables: {t: (None if "localview" in t else 7) for t in tables})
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


def test_second_launch_while_running_is_refused(env):
    m, c, launched = env
    assert c.req("POST", "/api/batch-jobs/sources/tpc/refresh?dry_run=false").status_code == 200
    r = c.req("POST", "/api/batch-jobs/sources/localview/refresh?dry_run=false")
    assert r.status_code == 409 and "already running" in r.json()["detail"]


def test_unknown_source_is_404(env):
    _, c, _ = env
    assert c.req("POST", "/api/batch-jobs/sources/nope/refresh?dry_run=true").status_code == 404
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest tests/test_batch_job_sources_1623.py -v`
Expected: FAIL (no `batch_job_sources.py`)

- [ ] **Step 3: Implement `api/routes/batch_job_sources.py`**

```python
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
```

In `api/main.py`, add `from api.routes import batch_job_sources as batch_job_sources_routes` next to the
`batch_jobs_routes` import, and `app.include_router(batch_job_sources_routes.router, prefix="/api")` **before**
`app.include_router(batch_jobs_routes.router, prefix="/api")` so `/batch-jobs/sources` is not captured by a
`/batch-jobs/{...}` path in the older router.

- [ ] **Step 4: Run tests to verify they pass**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest tests/test_batch_job_sources_1623.py tests/test_source_refresh_gates_1623.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add api/routes/batch_job_sources.py api/main.py tests/test_batch_job_sources_1623.py
git commit -m "feat(api): list and refresh data sources from /api/batch-jobs/sources

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: LocalView downloader

**Files:**
- Create: `packages/ingestion/src/ingestion/localview/download.py`
- Test: `packages/ingestion/tests/test_localview_download.py`
- Modify: `packages/ingestion/tests/test_source_registry.py` (remove the Task 1 `xfail` mark)

**Interfaces:**
- Produces: CLI `python -m ingestion.localview.download [--dest data/cache/localview] [--pattern meetings.*.parquet] [--dry-run]`;
  functions `list_files(client: httpx.Client) -> list[dict]` (each `{"id": int, "name": str, "size": int}`) and
  `download(client, files, dest: Path, *, dry_run: bool) -> dict` returning `{"downloaded": int, "skipped": int}`.
- API used (public, no key): `GET https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/NJTBEM`
  → `data.latestVersion.files[].dataFile.{id, filename, originalFileName, filesize, originalFileSize}`;
  file bytes from `GET https://dataverse.harvard.edu/api/access/datafile/{id}?format=original` (original format, so
  parquet stays parquet).

- [ ] **Step 1: Write the failing test** (mocked transport, no network)

```python
"""#1623: the LocalView downloader lists the Dataverse dataset and skips files already present."""
from __future__ import annotations

from pathlib import Path

import httpx

from ingestion.localview.download import download, list_files

META = {"data": {"latestVersion": {"files": [
    {"dataFile": {"id": 11, "filename": "meetings.2023.tab", "originalFileName": "meetings.2023.parquet", "originalFileSize": 4}},
    {"dataFile": {"id": 12, "filename": "README.txt", "filesize": 3}},
]}}}


def handler(req: httpx.Request) -> httpx.Response:
    if "/api/datasets/" in req.url.path:
        assert req.headers["user-agent"].startswith("open-navigator")
        return httpx.Response(200, json=META)
    if req.url.path.endswith("/datafile/11"):
        assert req.url.params.get("format") == "original"
        return httpx.Response(200, content=b"PAR1")
    return httpx.Response(404)


def client():
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://dataverse.harvard.edu",
                        headers={"User-Agent": "open-navigator (+https://www.communityone.com)"})


def test_list_files_uses_original_names_and_sizes():
    files = list_files(client())
    assert {"id": 11, "name": "meetings.2023.parquet", "size": 4} in files


def test_download_writes_matching_files_and_skips_present(tmp_path: Path):
    files = [f for f in list_files(client()) if f["name"].startswith("meetings.")]
    assert download(client(), files, tmp_path, dry_run=False) == {"downloaded": 1, "skipped": 0}
    assert (tmp_path / "meetings.2023.parquet").read_bytes() == b"PAR1"
    assert download(client(), files, tmp_path, dry_run=False) == {"downloaded": 0, "skipped": 1}


def test_dry_run_writes_nothing(tmp_path: Path):
    files = [{"id": 11, "name": "meetings.2023.parquet", "size": 4}]
    assert download(client(), files, tmp_path, dry_run=True) == {"downloaded": 0, "skipped": 0}
    assert not any(tmp_path.iterdir())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_localview_download.py -v`
Expected: FAIL (`ModuleNotFoundError: ingestion.localview.download`)

- [ ] **Step 3: Implement**

```python
"""Download the LocalView meeting dataset from Harvard Dataverse (#1623).

Public dataset doi:10.7910/DVN/NJTBEM. Files land in data/cache/localview/, where ingestion.localview.events reads them.
Identifies as open-navigator, asks for each file's original format (so parquet stays parquet), and skips files already
present with the expected size.

    python -m ingestion.localview.download --dry-run
    python -m ingestion.localview.download
"""
from __future__ import annotations

import argparse
import fnmatch
from pathlib import Path

import httpx
from loguru import logger

from core_lib.paths import repo_root

DOI = "doi:10.7910/DVN/NJTBEM"
BASE = "https://dataverse.harvard.edu"
UA = "open-navigator (+https://www.communityone.com)"


def list_files(client: httpx.Client) -> list[dict]:
    r = client.get("/api/datasets/:persistentId/", params={"persistentId": DOI})
    r.raise_for_status()
    out = []
    for f in r.json()["data"]["latestVersion"]["files"]:
        df = f["dataFile"]
        out.append({"id": int(df["id"]),
                    "name": df.get("originalFileName") or df["filename"],
                    "size": int(df.get("originalFileSize") or df.get("filesize") or 0)})
    return out


def download(client: httpx.Client, files: list[dict], dest: Path, *, dry_run: bool) -> dict:
    done = skipped = 0
    for f in files:
        target = dest / f["name"]
        if target.exists() and target.stat().st_size == f["size"]:
            skipped += 1
            continue
        logger.info("{} {} ({:,} bytes)", "would fetch" if dry_run else "fetch", f["name"], f["size"])
        if dry_run:
            continue
        dest.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(target.suffix + ".part")
        with client.stream("GET", f"/api/access/datafile/{f['id']}", params={"format": "original"}) as r:
            r.raise_for_status()
            with part.open("wb") as fh:
                for chunk in r.iter_bytes(1 << 20):
                    fh.write(chunk)
        part.replace(target)
        done += 1
    return {"downloaded": done, "skipped": skipped}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dest", type=Path, default=repo_root(__file__) / "data" / "cache" / "localview")
    ap.add_argument("--pattern", default="meetings.*.parquet")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with httpx.Client(base_url=BASE, headers={"User-Agent": UA}, timeout=120, follow_redirects=True) as c:
        files = [f for f in list_files(c) if fnmatch.fnmatch(f["name"], a.pattern)]
        if not files:
            logger.error("no files in {} match {}", DOI, a.pattern)
            return 1
        res = download(c, files, a.dest, dry_run=a.dry_run)
    logger.success("LocalView: {downloaded} downloaded, {skipped} already present", **res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Remove the `xfail` mark from `test_every_command_module_exists`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `/home/developer/projects/open-navigator/.venv/bin/python -m pytest packages/ingestion/tests/test_localview_download.py packages/ingestion/tests/test_source_registry.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add packages/ingestion/src/ingestion/localview/download.py packages/ingestion/tests/test_localview_download.py packages/ingestion/tests/test_source_registry.py
git commit -m "feat(ingestion): download the LocalView dataset from Harvard Dataverse

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Data sources panel

**Files:**
- Modify: `web_app/src/api/batchJobs.ts` (append types + 2 functions)
- Create: `web_app/src/components/batch/DataSourcesPanel.tsx`
- Create: `web_app/src/components/batch/dataSourcesLogic.ts`
- Create: `web_app/src/components/batch/dataSourcesLogic.test.ts`
- Modify: `web_app/src/pages/BatchJobStatusPage.tsx` (render `<DataSourcesPanel />` below the pipeline stage section)

**Interfaces:**
- Consumes: Task 4 endpoints.
- Produces: `fetchDataSources(): Promise<DataSourcesPayload>`, `refreshDataSource(key: string, dryRun: boolean): Promise<RefreshResult>`,
  component `DataSourcesPanel` (no props).

- [ ] **Step 1: Write the failing test** (plain logic test; the web app has no DOM testing library, and this follows its existing tests)

```ts
import { describe, expect, it } from 'vitest'
import { formatCount, refreshState } from './dataSourcesLogic'

const row = (over = {}) => ({
  key: 'tpc', label: 'TPC', cost_class: 'free', docs_url: '', bronze_tables: ['bronze_jurisdiction_tpc'],
  rows: { bronze_jurisdiction_tpc: 7 }, last_refresh_at: null, last_state: null, running: false, blocked_reason: null, ...over,
})

describe('refreshState', () => {
  it('is disabled with the server reason when blocked', () => {
    expect(refreshState(row({ blocked_reason: 'needs 32 GB free on C:, has 19 GB' })))
      .toEqual({ disabled: true, reason: 'needs 32 GB free on C:, has 19 GB' })
  })
  it('is disabled while running', () => {
    expect(refreshState(row({ running: true }))).toEqual({ disabled: true, reason: 'refresh running' })
  })
  it('is enabled otherwise', () => {
    expect(refreshState(row())).toEqual({ disabled: false, reason: null })
  })
})

describe('formatCount', () => {
  it('renders a missing count as an em dash, never a number', () => {
    expect(formatCount(null)).toBe('—')
    expect(formatCount(1234)).toBe((1234).toLocaleString())
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd web_app && npx vitest run src/components/batch/dataSourcesLogic.test.ts`
Expected: FAIL (cannot resolve `./dataSourcesLogic`)

- [ ] **Step 3: Implement**

Append to `web_app/src/api/batchJobs.ts`:

```ts
// #1623: refresh public data sources from the batch-jobs page.
export type DataSourceRow = {
  key: string
  label: string
  cost_class: 'free' | 'needs_vpn' | 'needs_key' | 'billed' | string
  docs_url: string
  bronze_tables: string[]
  rows: Record<string, number | null>
  last_refresh_at: string | null
  last_state: string | null
  running: boolean
  blocked_reason: string | null
}
export type DataSourcesPayload = { sources: DataSourceRow[]; disk_free_gb: number | null; launch_enabled: boolean }
export type RefreshResult = { job_id: string | null; dry_run: boolean; commands: string[][]; started: boolean; refused_reason: string | null }

export function fetchDataSources(): Promise<DataSourcesPayload> {
  return getJson<DataSourcesPayload>('/api/batch-jobs/sources', new URLSearchParams())
}

export async function refreshDataSource(key: string, dryRun: boolean): Promise<RefreshResult> {
  const r = await tracedFetch(`/api/batch-jobs/sources/${encodeURIComponent(key)}/refresh?dry_run=${dryRun}`, {
    method: 'POST',
    headers: authHeaders(),
  })
  const body = await r.json()
  if (!r.ok) throw new Error((body as { detail?: string }).detail || `HTTP ${r.status}`)
  return body as RefreshResult
}
```

`web_app/src/components/batch/dataSourcesLogic.ts`:

```ts
import type { DataSourceRow } from '../../api/batchJobs'

/** Whether Refresh is clickable, and the reason shown when it is not (server reason first). */
export function refreshState(s: Pick<DataSourceRow, 'blocked_reason' | 'running'>): { disabled: boolean; reason: string | null } {
  if (s.blocked_reason) return { disabled: true, reason: s.blocked_reason }
  if (s.running) return { disabled: true, reason: 'refresh running' }
  return { disabled: false, reason: null }
}

/** A row count from the API, or an em dash when the table is missing. Never estimated. */
export function formatCount(n: number | null | undefined): string {
  return n == null ? '—' : n.toLocaleString()
}
```

`web_app/src/components/batch/DataSourcesPanel.tsx`:

```tsx
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { fetchDataSources, refreshDataSource, type DataSourceRow } from '../../api/batchJobs'
import { formatCount, refreshState } from './dataSourcesLogic'

// #1623: one row per refreshable source. Counts come only from the API; a missing count shows an em dash.

const COST_LABEL: Record<string, string> = { free: 'Free', needs_vpn: 'Needs VPN', needs_key: 'Needs API key', billed: 'Billed' }

export function DataSourcesTable({ rows, onPreview, onRefresh }: {
  rows: DataSourceRow[]
  onPreview: (key: string) => void
  onRefresh: (key: string) => void
}) {
  return (
    <table className="min-w-full text-sm">
      <thead className="text-left text-xs uppercase text-slate-500">
        <tr><th className="px-3 py-2">Source</th><th className="px-3 py-2">Rows</th><th className="px-3 py-2">Last refreshed</th><th className="px-3 py-2" /></tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((s) => {
          const st = refreshState(s)
          return (
          <tr key={s.key} className="align-top">
            <td className="px-3 py-2">
              <div className="font-medium text-slate-900">{s.label}</div>
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-700">{COST_LABEL[s.cost_class] ?? s.cost_class}</span>
            </td>
            <td className="px-3 py-2 tabular-nums text-slate-700">
              {Object.entries(s.rows).map(([t, n]) => (
                <div key={t} title={t}>{formatCount(n)}</div>
              ))}
            </td>
            <td className="px-3 py-2 text-slate-700">
              {s.running ? 'Running…' : s.last_refresh_at ? `${new Date(s.last_refresh_at).toLocaleString()} (${s.last_state})` : '—'}
            </td>
            <td className="px-3 py-2 text-right">
              <button type="button" className="mr-2 text-xs font-medium text-teal-700 hover:underline" onClick={() => onPreview(s.key)}>
                Preview
              </button>
              <button type="button" aria-label={`Refresh ${s.key}`} disabled={st.disabled}
                onClick={() => onRefresh(s.key)}
                className="rounded bg-teal-700 px-2.5 py-1 text-xs font-medium text-white disabled:opacity-40">
                Refresh
              </button>
              {st.reason ? <div className="mt-1 text-[11px] text-slate-500">{st.reason}</div> : null}
            </td>
          </tr>
          )
        })}
      </tbody>
    </table>
  )
}

export default function DataSourcesPanel() {
  const qc = useQueryClient()
  const [preview, setPreview] = useState<{ key: string; commands: string[][] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { data, isLoading } = useQuery({ queryKey: ['batch-data-sources'], queryFn: fetchDataSources, refetchInterval: 15_000 })
  const run = useMutation({
    mutationFn: ({ key, dryRun }: { key: string; dryRun: boolean }) => refreshDataSource(key, dryRun),
    onSuccess: (r, v) => {
      setError(null)
      if (v.dryRun) setPreview({ key: v.key, commands: r.commands })
      else void qc.invalidateQueries({ queryKey: ['batch-data-sources'] })
    },
    onError: (e) => setError((e as Error).message),
  })
  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-baseline justify-between border-b border-slate-100 px-4 py-2">
        <h2 className="text-sm font-semibold text-slate-900">Data sources</h2>
        <span className="text-xs text-slate-500">
          C: free {data?.disk_free_gb == null ? '—' : `${data.disk_free_gb} GB`} · launches {data?.launch_enabled ? 'on' : 'off'}
        </span>
      </div>
      {isLoading ? <p className="px-4 py-3 text-sm text-slate-500">Loading…</p> : null}
      {error ? <p className="px-4 py-2 text-sm text-red-700">{error}</p> : null}
      {data ? (
        <DataSourcesTable rows={data.sources}
          onPreview={(key) => run.mutate({ key, dryRun: true })}
          onRefresh={(key) => run.mutate({ key, dryRun: false })} />
      ) : null}
      {preview ? (
        <pre className="m-4 overflow-x-auto rounded bg-slate-50 p-3 text-xs text-slate-700">
          {`${preview.key}:\n` + preview.commands.map((c) => c.join(' ')).join('\n')}
        </pre>
      ) : null}
    </section>
  )
}
```

In `BatchJobStatusPage.tsx`, `import DataSourcesPanel from '../components/batch/DataSourcesPanel'` and render
`<DataSourcesPanel />` directly after the closing `</section>` of the pipeline-stage section (inside the same fragment).

- [ ] **Step 4: Run tests, typecheck, lint**

Run: `cd web_app && npx vitest run src/components/batch/dataSourcesLogic.test.ts && npx tsc --noEmit -p . && npx eslint src/components/batch src/api/batchJobs.ts`
Expected: 4 tests PASS; tsc and eslint clean.

- [ ] **Step 5: Commit**

```bash
git add web_app/src/api/batchJobs.ts web_app/src/components/batch web_app/src/pages/BatchJobStatusPage.tsx
git commit -m "feat(web): Data sources panel on the batch-jobs page

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Docs, full check, PR

**Files:**
- Modify: `web_docs/docs/development/data-source-refresh.md` (add "How to add a source": one YAML entry, cost class, test)

- [ ] **Step 1:** Add the "How to add a source" section (edit the registry, pick a `cost_class`, run
  `pytest packages/ingestion/tests/test_source_registry.py`).
- [ ] **Step 2:** Run everything touched, with no database DSN set:

```bash
env -u TEST_PG_DSN -u TEST_DATABASE_URL /home/developer/projects/open-navigator/.venv/bin/python -m pytest \
  packages/ingestion/tests/test_source_registry.py packages/ingestion/tests/test_run_refresh.py \
  packages/ingestion/tests/test_localview_download.py tests/test_source_refresh_gates_1623.py \
  tests/test_batch_job_sources_1623.py -v
cd web_app && npx vitest run src/components/batch && npx tsc --noEmit -p .
```

Expected: all PASS.
- [ ] **Step 3:** Commit the doc, push, and open the PR with `Closes #1623`, then run `/pr-review`.

```bash
git add web_docs/docs/development/data-source-refresh.md
git commit -m "docs(batch-jobs): how to add a refreshable data source

Refs #1623

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
gh pr create --base main --title "feat(batch-jobs): refresh public data sources from the batch-jobs page" --body "Closes #1623 …"
```

**Not in this plan (by design):** running any real refresh. The first real LocalView/TPC refresh happens only after
Windows C: has at least 35 GB free and the owner says go.
