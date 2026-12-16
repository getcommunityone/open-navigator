"""Launch gates and command building for data-source refresh (#1623).

Pure functions: no database, no subprocess. The route (api/routes/batch_job_sources.py) feeds them live values.
"""
from __future__ import annotations

import os
import re
import shutil
from typing import Mapping, Optional
from urllib.parse import urlparse

from ingestion.sources.registry import Source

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
    if not dsn:
        return None
    try:
        host = urlparse(dsn).hostname
    except ValueError:
        return None
    return dsn if host in _LOCAL_HOSTS else None


_OPENSTATES_MONTH_DB = re.compile(r"^openstates_(\d{4})_(\d{2})$")


def openstates_dump_month(env: Mapping[str, str]) -> Optional[str]:
    """The dump month of the OpenStates copy in use, read from OPENSTATES_DATABASE_URL's database name (#2183).

    A copy restored by ``ingestion.openstates.restore`` is named ``openstates_<yyyy>_<mm>``; any other name (the
    hand-loaded ``openstates``) has no known month and answers None, never a guess.
    """
    url = (env.get("OPENSTATES_DATABASE_URL") or "").strip()
    if not url:
        return None
    try:
        db = urlparse(url).path.lstrip("/")
    except ValueError:
        return None
    m = _OPENSTATES_MONTH_DB.match(db)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def blocked_reason(src: Source, *, enabled: bool, free_gb: Optional[float], running_key: Optional[str],
                   dsn: Optional[str]) -> Optional[str]:
    if not src.refreshable:
        return "no load command: this source is only listed"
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


def commands(src: Source, python: str) -> list[list[str]]:
    return [[python, *c] for c in (src.download_cmd, src.load_cmd) if c]
