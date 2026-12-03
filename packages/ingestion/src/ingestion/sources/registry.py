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
