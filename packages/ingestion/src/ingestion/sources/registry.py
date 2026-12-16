"""Data sources the batch-jobs page lists, and the ones it can refresh (#1623, #4089).

The YAML next to this file is the single place to add a source. ``load_registry`` validates every entry and raises
``ValueError`` naming the problem, so a bad edit fails at import time in tests, not at launch.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

COST_CLASSES: tuple[str, ...] = ("free", "needs_vpn", "needs_key", "billed")
# #2183: a source may name a schedule; it runs on it only when its key is listed in SOURCES_SCHEDULE_ENABLED.
SCHEDULES: tuple[str, ...] = ("", "monthly_first")
SCHEDULE_ENV = "SOURCES_SCHEDULE_ENABLED"
# #4089: columns a loader stamps when it writes a row, best first. Dates that belong to the record itself (published_at,
# source_updated_at, event_date, created_at) are never used: they don't say when we loaded it.
LOADED_COLUMNS: tuple[str, ...] = (
    "loaded_at", "ingestion_date", "ingested_at", "synced_at", "fetched_at", "last_seen_at", "scraped_at",
)
NO_LOADED_COLUMN = "none"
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
    schedule: str = ""
    loaded_column: str = ""  # "" = the first of LOADED_COLUMNS the table has; NO_LOADED_COLUMN = the tables don't date it

    @property
    def refreshable(self) -> bool:
        """Whether the page can launch it; a source without a load command is only listed (#4089)."""
        return bool(self.load_cmd)


def schedule_enabled_keys(env: Mapping[str, str] | None = None) -> frozenset[str]:
    """Keys listed in SOURCES_SCHEDULE_ENABLED (comma separated). Empty, the default, means every schedule is off."""
    raw = (os.environ if env is None else env).get(SCHEDULE_ENV, "")
    return frozenset(k.strip() for k in raw.split(",") if k.strip())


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
        load = _cmd(e, "load_cmd", key)
        download = _cmd(e, "download_cmd", key)
        if download and not load:
            raise ValueError(f"{key}: download_cmd needs a load_cmd")
        cost = str(e.get("cost_class") or "")
        if cost not in COST_CLASSES and (load or cost):  # a listed-only source may leave it out
            raise ValueError(f"{key}: cost_class {cost!r} not in {COST_CLASSES}")
        schedule = str(e.get("schedule") or "")
        if schedule not in SCHEDULES:
            raise ValueError(f"{key}: schedule {schedule!r} not in {SCHEDULES}")
        if schedule and cost == "billed":
            raise ValueError(f"{key}: a billed source cannot have a schedule")
        if schedule and not load:
            raise ValueError(f"{key}: a source without a load_cmd cannot have a schedule")
        loaded_column = str(e.get("loaded_column") or "")
        if loaded_column and not loaded_column.isidentifier():
            raise ValueError(f"{key}: loaded_column {loaded_column!r} is not a column name")
        out[key] = Source(
            key=key,
            label=str(e.get("label") or key),
            bronze_tables=tables,
            download_cmd=download,
            load_cmd=load,
            cost_class=cost,
            expected_gb=float(e.get("expected_gb") or 0),
            docs_url=str(e.get("docs_url") or ""),
            schedule=schedule,
            loaded_column=loaded_column,
        )
    return out
