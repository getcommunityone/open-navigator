"""Hosts that refused us, remembered from one run to the next (#5725).

A 403, a 429 or a bot check stops a host for the rest of a run (``PoliteClient.stopped_hosts``, and the same in
``doctext``). A nightly job starts a new client each night, so without this file it would ask the same host again the
next night. The portal read and the text read share the file: a host that refused one isn't asked by the other either.

The file is ``data/cache/platform_meetings/refused_hosts.json``: ``{host: {"at": ISO time, "why": "http_429"}}``.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from loguru import logger

FILE_NAME = "refused_hosts.json"
#: Days a host is left alone after it refused us.
WAIT_DAYS = 7
#: The text read notes a refusal from the thread that got it.
_LOCK = threading.Lock()


def default_path() -> Path:
    from scrapers.discovery.survey_meeting_sources import repo_root

    return repo_root() / "data" / "cache" / "platform_meetings" / FILE_NAME


def bare(host: str) -> str:
    """``www.x.gov`` and ``x.gov`` are one server."""
    return (host or "").lower().removeprefix("www.")


def recent(path: Path, *, now: datetime | None = None) -> dict[str, str]:
    """``host -> why`` for the hosts that refused us in the last :data:`WAIT_DAYS` days."""
    oldest = (now or datetime.now(UTC)) - timedelta(days=WAIT_DAYS)
    return {host: row["why"] for host, row in _load(path).items() if datetime.fromisoformat(row["at"]) > oldest}


def note(path: Path, hosts: Mapping[str, object], *, now: datetime | None = None) -> None:
    """Add hosts that refused us just now. Older entries stay, and a host already there gets the new time."""
    if not hosts:
        return
    at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    with _LOCK:
        rows = _load(path) | {host: {"at": at, "why": str(why)} for host, why in hosts.items()}
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(f".{os.getpid()}.part")
        part.write_text(json.dumps(rows, indent=2, sort_keys=True), encoding="utf-8")
        part.replace(path)
    logger.warning("{} host(s) refused us and are left alone for {} days: {}", len(hosts), WAIT_DAYS,
                   ", ".join(sorted(hosts)))


def _load(path: Path) -> dict[str, dict[str, str]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
