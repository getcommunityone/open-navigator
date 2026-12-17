"""Resolve the target Postgres URL for CommunityOne Navigator writers (#1627).

By default (``target="dev"``), writers resolve ONLY:
    1. ``OPEN_NAVIGATOR_DATABASE_URL`` — explicit dev/local override
    2. ``NEON_DATABASE_URL_DEV``       — dev database target

Writers never fall through to ``NEON_DATABASE_URL`` (production Neon),
``DATABASE_URL``, or a hardcoded localhost DSN. Targeting production requires
passing ``target="prod"`` explicitly (via ``--target prod`` on writer CLIs).
"""

from __future__ import annotations

import os
import re
from typing import Literal
from urllib.parse import urlparse

TargetName = Literal["dev", "prod"]

_DEV_ENV_VARS = ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV")
_PROD_ENV_VARS = ("NEON_DATABASE_URL_PROD", "NEON_DATABASE_URL")
_KV_PAIR_RE = re.compile(r"(?:^|\s)(host|port|dbname)=('[^']*'|\"[^\"]*\"|\S+)")


def dsn_host(dsn: str) -> str:
    """Return ``host[:port][/db]`` of a Postgres DSN with no credentials."""
    raw = (dsn or "").strip()
    if "://" not in raw:
        # Handle libpq key=value DSNs without ever echoing password=/user= tokens.
        kv = {m.group(1): m.group(2).strip("'\"") for m in _KV_PAIR_RE.finditer(raw)}
        host = kv.get("host") or "unknown-host"
        host_port = f"{host}:{kv['port']}" if kv.get("port") else host
        db = kv.get("dbname", "")
        return f"{host_port}/{db}" if db else host_port

    parsed = urlparse(raw)
    host = parsed.hostname or "unknown-host"
    try:
        port = parsed.port
    except ValueError:
        port = None
    host_port = f"{host}:{port}" if port else host
    db = (parsed.path or "").lstrip("/") if parsed.hostname else ""
    return f"{host_port}/{db}" if db else host_port


def resolve_target_database_url(target: TargetName = "dev") -> str:
    """Resolve the target Postgres URL for writers.

    ``target="dev"`` (default) checks ``OPEN_NAVIGATOR_DATABASE_URL``, then
    ``NEON_DATABASE_URL_DEV``, and raises ``RuntimeError`` when neither is set.
    It never returns ``NEON_DATABASE_URL`` or ``DATABASE_URL``.

    ``target="prod"`` checks ``NEON_DATABASE_URL_PROD``, then
    ``NEON_DATABASE_URL``, and raises ``RuntimeError`` when neither is set.
    """
    if target == "dev":
        for var in _DEV_ENV_VARS:
            val = (os.getenv(var) or "").strip()
            if val:
                return val
        raise RuntimeError(
            "No dev database URL configured: set OPEN_NAVIGATOR_DATABASE_URL or "
            "NEON_DATABASE_URL_DEV (writers never fall back to NEON_DATABASE_URL; "
            "pass --target prod explicitly to write to production)."
        )
    if target == "prod":
        for var in _PROD_ENV_VARS:
            val = (os.getenv(var) or "").strip()
            if val:
                return val
        raise RuntimeError(
            "--target prod requires NEON_DATABASE_URL_PROD or NEON_DATABASE_URL to be set."
        )
    raise ValueError(f"unknown target {target!r} (expected 'dev' or 'prod')")
