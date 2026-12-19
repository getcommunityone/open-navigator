#!/usr/bin/env python3
"""Read-only audit and dry-run SQL generator for the local Postgres warehouse (#3642).

Connects strictly read-only to cluster ``16/navigator`` (port 5433 by default),
compares live ``pg_settings`` against the documented target profile in
``web_docs/docs/development/dbt-warehouse-performance.md``, and prints live memory,
cache-hit, checkpoint, and temp-spill diagnostics.

Never runs ``ALTER SYSTEM``, never restarts Postgres, and never emits
``ALTER SYSTEM RESET ALL`` (which would remove ``temp_file_limit = 5GB``).

Usage:
    python scripts/maintenance/check_postgres_tuning.py
    python scripts/maintenance/check_postgres_tuning.py --emit-sql
    python scripts/maintenance/check_postgres_tuning.py --emit-undo
    python scripts/maintenance/check_postgres_tuning.py --check
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

EXPECTED_CLUSTER_NAME = "16/navigator"
DEFAULT_PORT = 5433
DEFAULT_DB = "open_navigator"
DEFAULT_HOST = "localhost"
DEFAULT_USER = "postgres"

_UNIT_BYTES = {
    "B": 1,
    "kB": 1024,
    "MB": 1024**2,
    "GB": 1024**3,
    "TB": 1024**4,
    "8kB": 8 * 1024,
}

_UNIT_MS = {
    "ms": 1,
    "s": 1000,
    "min": 60 * 1000,
    "h": 3600 * 1000,
}


@dataclass(frozen=True)
class TargetSetting:
    name: str
    target: str
    requires_restart: bool
    category: str  # "memory", "io", "wal", "observability", "guard"
    note: str = ""


TARGET_SETTINGS: tuple[TargetSetting, ...] = (
    # Guard (never reset!)
    TargetSetting("temp_file_limit", "5GB", False, "guard", "Protects disk from runaway spills"),
    # Reload-only (already applied in postgresql.auto.conf as of 2026-12-19)
    TargetSetting("max_wal_size", "4GB", False, "wal"),
    TargetSetting("min_wal_size", "1GB", False, "wal"),
    TargetSetting("checkpoint_timeout", "15min", False, "wal"),
    TargetSetting("wal_compression", "lz4", False, "wal"),
    TargetSetting("work_mem", "32MB", False, "memory"),
    TargetSetting("maintenance_work_mem", "256MB", False, "memory"),
    TargetSetting("autovacuum_work_mem", "256MB", False, "memory"),
    TargetSetting("effective_cache_size", "8GB", False, "memory"),
    TargetSetting("effective_io_concurrency", "200", False, "io"),
    TargetSetting("maintenance_io_concurrency", "100", False, "io"),
    TargetSetting("log_temp_files", "100MB", False, "observability"),
    TargetSetting("track_io_timing", "on", False, "observability"),
    TargetSetting("log_autovacuum_min_duration", "5min", False, "observability"),
    # Additional reload-only recommendations (optional/pending owner yes)
    TargetSetting("random_page_cost", "1.1", False, "io", "SSD/NVMe default vs HDD factory 4"),
    TargetSetting("jit", "off", False, "memory", "Avoids JIT compile spikes; dbt/API already override"),
    # Restart-required (waiting on owner restart of 16/navigator)
    TargetSetting("shared_buffers", "2GB", True, "memory", "Conservative for 23 GiB WSL2 host"),
    TargetSetting("wal_buffers", "64MB", True, "wal"),
    TargetSetting(
        "shared_preload_libraries",
        "pg_stat_statements,auto_explain",
        True,
        "observability",
    ),
    TargetSetting("track_activity_query_size", "8192", True, "observability"),
)


def _parse_bytes(value: str, unit: str | None = None) -> int | None:
    s = value.strip()
    if unit and unit in _UNIT_BYTES and s.lstrip("-").isdigit():
        return int(s) * _UNIT_BYTES[unit]
    for suffix in ("TB", "GB", "MB", "kB", "B"):
        if s.endswith(suffix) and s[: -len(suffix)].strip().lstrip("-").isdigit():
            return int(s[: -len(suffix)].strip()) * _UNIT_BYTES[suffix]
    return None


def _parse_ms(value: str, unit: str | None = None) -> int | None:
    s = value.strip()
    if unit and unit in _UNIT_MS and s.lstrip("-").isdigit():
        return int(s) * _UNIT_MS[unit]
    for suffix in ("min", "ms", "h", "s"):
        if s.endswith(suffix) and s[: -len(suffix)].strip().lstrip("-").isdigit():
            return int(s[: -len(suffix)].strip()) * _UNIT_MS[suffix]
    return None


def _format_current(raw: str, unit: str | None) -> str:
    if not unit or raw.strip() == "-1":
        return raw
    if unit in _UNIT_BYTES and raw.lstrip("-").isdigit():
        b = int(raw) * _UNIT_BYTES[unit]
        if b > 0 and b % (1024**3) == 0:
            return f"{b // (1024**3)}GB"
        if b > 0 and b % (1024**2) == 0:
            return f"{b // (1024**2)}MB"
        if b > 0 and b % 1024 == 0:
            return f"{b // 1024}kB"
        return f"{b}B"
    if unit in _UNIT_MS and raw.lstrip("-").isdigit():
        ms = int(raw) * _UNIT_MS[unit]
        if ms > 0 and ms % 60000 == 0:
            return f"{ms // 60000}min"
        if ms > 0 and ms % 1000 == 0:
            return f"{ms // 1000}s"
        return f"{ms}ms"
    return f"{raw}{unit}"


def setting_matches(name: str, raw: str, unit: str | None, target: str) -> bool:
    """Return True if a live pg_settings row equals the target value."""
    if name == "shared_preload_libraries":
        live_set = {x.strip() for x in raw.split(",") if x.strip()}
        target_set = {x.strip() for x in target.split(",") if x.strip()}
        return live_set == target_set

    if raw.strip().lower() == target.strip().lower():
        return True

    live_b = _parse_bytes(raw, unit)
    tgt_b = _parse_bytes(target)
    if live_b is not None and tgt_b is not None:
        return live_b == tgt_b

    live_ms = _parse_ms(raw, unit)
    tgt_ms = _parse_ms(target)
    if live_ms is not None and tgt_ms is not None:
        return live_ms == tgt_ms

    try:
        return float(raw) == float(target)
    except ValueError:
        return False


def format_alter_system_sql(settings: list[TargetSetting], *, include_restart: bool) -> list[str]:
    lines: list[str] = []
    selected = [s for s in settings if s.requires_restart == include_restart]
    for s in selected:
        val = f"'{s.target}'" if not s.target.replace(".", "", 1).isdigit() else s.target
        lines.append(f"ALTER SYSTEM SET {s.name} = {val};")
    if lines and not include_restart:
        lines.append("SELECT pg_reload_conf();")
    return lines


def format_undo_sql(settings: tuple[TargetSetting, ...] = TARGET_SETTINGS) -> list[str]:
    """Emit per-setting RESET statements, never RESET ALL (preserves temp_file_limit)."""
    lines = [
        "-- Never run ALTER SYSTEM RESET ALL (would remove temp_file_limit = 5GB).",
    ]
    for s in settings:
        if s.category == "guard":
            continue
        lines.append(f"ALTER SYSTEM RESET {s.name};")
    lines.append("SELECT pg_reload_conf();")
    lines.append("-- Restart-required settings also need: sudo pg_ctlcluster 16 navigator restart")
    return lines


def _load_password() -> str:
    pw = os.environ.get("POSTGRES_PASSWORD", "")
    if pw:
        return pw
    repo_env = Path(__file__).resolve().parents[2] / ".env"
    for env_path in (Path(".env"), repo_env, Path.home() / "projects/open-navigator/.env"):
        if env_path.is_file():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("POSTGRES_PASSWORD="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _connect_readonly(args: argparse.Namespace):
    import psycopg2

    conn = psycopg2.connect(
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=_load_password(),
    )
    conn.set_session(readonly=True, autocommit=True)
    return conn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Postgres tuning audit for 16/navigator (#3642).")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--dbname", default=DEFAULT_DB)
    parser.add_argument("--user", default=DEFAULT_USER)
    parser.add_argument("--emit-sql", action="store_true", help="Print ALTER SYSTEM SQL for drifted settings only.")
    parser.add_argument("--emit-undo", action="store_true", help="Print safe per-setting ALTER SYSTEM RESET SQL.")
    parser.add_argument("--check", action="store_true", help="Exit 1 if any target setting differs from live.")
    args = parser.parse_args(argv)

    if args.emit_undo:
        print("\n".join(format_undo_sql()))
        return 0

    conn = _connect_readonly(args)
    try:
        cur = conn.cursor()
        cur.execute("SHOW cluster_name")
        cluster_name = cur.fetchone()[0]
        if cluster_name != EXPECTED_CLUSTER_NAME:
            print(
                f"WARNING: connected to cluster '{cluster_name}', expected '{EXPECTED_CLUSTER_NAME}' "
                f"(never apply navigator settings to 16/main).",
                file=sys.stderr,
            )

        names = [s.name for s in TARGET_SETTINGS]
        cur.execute(
            """
            SELECT name, setting, unit, source, pending_restart
            FROM pg_settings
            WHERE name = ANY(%s)
            """,
            (names,),
        )
        live = {row[0]: row[1:] for row in cur.fetchall()}

        drifted: list[TargetSetting] = []
        print(f"Cluster: {cluster_name} ({args.host}:{args.port}/{args.dbname})")
        print(f"{'setting':<30} {'live':<32} {'target':<32} {'status':<10} {'source'}")
        print("-" * 120)
        for s in TARGET_SETTINGS:
            row = live.get(s.name)
            if row is None:
                print(f"{s.name:<30} {'<missing>':<32} {s.target:<32} {'MISSING':<10}")
                drifted.append(s)
                continue
            raw, unit, source, pending = row
            ok = setting_matches(s.name, raw, unit, s.target)
            status = "PENDING" if pending else ("OK" if ok else ("RESTART" if s.requires_restart else "RELOAD"))
            if not ok or pending:
                drifted.append(s)
            print(f"{s.name:<30} {_format_current(raw, unit):<32} {s.target:<32} {status:<10} {source}")

        cur.execute(
            """
            SELECT pg_size_pretty(pg_database_size(current_database())),
                   temp_files, pg_size_pretty(temp_bytes),
                   round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 2)
            FROM pg_stat_database
            WHERE datname = current_database()
            """
        )
        db_size, temp_files, temp_pretty, hit_pct = cur.fetchone()
        cur.execute(
            """
            SELECT checkpoints_timed, checkpoints_req, buffers_checkpoint, buffers_backend, stats_reset
            FROM pg_stat_bgwriter
            """
        )
        cp_timed, cp_req, buf_cp, buf_be, stats_reset = cur.fetchone()
        total_buf = (buf_cp or 0) + (buf_be or 0)
        be_pct = (100.0 * buf_be / total_buf) if total_buf else 0.0

        print()
        print(f"DB size: {db_size} | cache hit: {hit_pct}% | temp: {temp_pretty} ({temp_files:,} files)")
        print(
            f"Checkpoints (since {stats_reset}): {cp_timed} timed, {cp_req} forced | "
            f"buffer writes: {buf_be:,} backend ({be_pct:.1f}%) vs {buf_cp:,} checkpoint"
        )

        if args.emit_sql and drifted:
            reload_sql = format_alter_system_sql(drifted, include_restart=False)
            restart_sql = format_alter_system_sql(drifted, include_restart=True)
            print()
            if reload_sql:
                print("-- Reload only (no restart needed):")
                print("\n".join(reload_sql))
            if restart_sql:
                print("-- Restart required (owner runs after stopping builds and checking free RAM):")
                print("\n".join(restart_sql))
                print("-- Then run: sudo pg_ctlcluster 16 navigator restart")
                if any(s.name == "shared_preload_libraries" for s in drifted):
                    print("-- And in open_navigator: CREATE EXTENSION IF NOT EXISTS pg_stat_statements;")

        if args.check and drifted:
            return 1
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
