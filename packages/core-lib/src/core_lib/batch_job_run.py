"""One parent row per batch job, plus a subtype for YouTube, GPU, or dbt (#3640).

``bronze.batch_job_run`` owns the command, status, start, finish, duration, and
exit code. YouTube, GPU, and dbt details live on ``batch_job_run_youtube``,
``batch_job_run_gpu``, and ``batch_job_run_dbt``. A dbt node's own time is a
``batch_job_run_step`` row.

Callers pass a DB-API connection (psycopg2). This module does not open one
except in ``try_record_*``, which swallows failures so a load or deploy still
finishes when the warehouse is unreachable. Nothing here logs a connection
string.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from core_lib.redact import redact_secrets

MIGRATION_NAME = "123_batch_job_run.sql"
JOB_KINDS = ("youtube", "gpu", "dbt", "load", "deploy")
_SECRET_URL = re.compile(r"://[^@\s/]+@")
_SECRET_KV = re.compile(r"(?i)\b(password|pwd)\s*=\s*\S+")

def recording_enabled() -> bool:
    """True unless recording is switched off, or this process is a pytest run.

    Load-tab tests drive the orchestrator against a fake command. They must
    not write a row into the developer's warehouse. Set
    ``BATCH_JOB_RUN_RECORD=1`` to record anyway.
    """
    flag = (os.environ.get("BATCH_JOB_RUN_RECORD") or "").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    if flag in ("1", "true", "yes", "on"):
        return True
    return "PYTEST_CURRENT_TEST" not in os.environ


def safe_error(exc: BaseException) -> str:
    """An error line with passwords and URL userinfo removed."""
    return scrub(str(exc))[:300]


def scrub(text: str) -> str:
    """``text`` with URL userinfo, ``password=`` values and known key formats replaced."""
    return redact_secrets(_SECRET_KV.sub(r"\1=***", _SECRET_URL.sub("://***@", text)))


def duration_from_bounds(started_at: Any, finished_at: Any) -> float | None:
    """Seconds from start to finish. ``None`` when either instant is missing."""
    started = parse_instant(started_at)
    finished = parse_instant(finished_at)
    if started is None or finished is None:
        return None
    return max(0.0, (finished - started).total_seconds())


def screen_elapsed(stored: float | None, summary_elapsed: float | None) -> float | None:
    """Elapsed seconds for the Extract Transform card.

    The stored ``duration_seconds`` wins when the parent row has one. Otherwise
    the summary value already measured from the clocks is kept. ``None`` stays
    empty so the screen can show an em dash instead of a made-up number.
    """
    if stored is not None:
        return round(float(stored), 1)
    if summary_elapsed is None:
        return None
    return round(float(summary_elapsed), 1)


def parse_instant(value: Any) -> datetime | None:
    """A timezone-aware datetime, or ``None`` when ``value`` is blank."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def selector_from_argv(argv: Sequence[str]) -> str | None:
    """The dbt ``--select`` / ``--selector`` tokens, not the rest of the command."""
    selected: list[str] = []
    tokens = list(argv)
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("--select", "-s", "--selector", "--model", "--models"):
            index += 1
            while index < len(tokens) and not str(tokens[index]).startswith("-"):
                selected.append(str(tokens[index]))
                index += 1
            continue
        index += 1
    joined = " ".join(selected).strip()
    return joined or None


def flag_value(argv: Sequence[str], flag: str) -> str | None:
    tokens = list(argv)
    if flag not in tokens:
        return None
    index = tokens.index(flag)
    if index + 1 >= len(tokens):
        return None
    value = str(tokens[index + 1]).strip()
    return value or None


def dbt_fields_from_run_results(data: Mapping[str, Any] | None) -> dict[str, Any]:
    """Split a ``run_results.json`` document into subtype fields and node steps.

    The full command line is not returned here. The parent row owns that.
    """
    if not isinstance(data, Mapping):
        return {
            "selector": None,
            "target_name": None,
            "invocation_id": None,
            "project_dir": None,
            "started_at": None,
            "finished_at": None,
            "elapsed_time": None,
            "invocation_command": None,
            "steps": [],
        }
    metadata = data.get("metadata") if isinstance(data.get("metadata"), Mapping) else {}
    args = data.get("args") if isinstance(data.get("args"), Mapping) else {}
    elapsed = data.get("elapsed_time")
    try:
        elapsed_time = float(elapsed) if elapsed is not None else None
    except (TypeError, ValueError):
        elapsed_time = None
    return {
        "selector": _selector_from_args(args),
        "target_name": _text(args.get("target")),
        "invocation_id": _text(metadata.get("invocation_id")),
        "project_dir": _text(args.get("project_dir")),
        "started_at": parse_instant(metadata.get("invocation_started_at")),
        "finished_at": parse_instant(metadata.get("generated_at")),
        "elapsed_time": elapsed_time,
        "invocation_command": _text(args.get("invocation_command")),
        "steps": _steps_from_results(data.get("results")),
    }


def migration_path() -> Path:
    """The checkout's migration file. Raises when this process is not in a checkout."""
    name = MIGRATION_NAME
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "packages" / "hosting" / "scripts" / "neon" / "migrations" / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(name)


def statements_from_migration(sql: str) -> list[str]:
    """SQL statements, with ``BEGIN`` / ``COMMIT`` and full-line comments removed."""
    lines: list[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        lines.append(line)
    statements: list[str] = []
    for chunk in "\n".join(lines).split(";"):
        statement = chunk.strip()
        if not statement or statement.upper() in ("BEGIN", "COMMIT"):
            continue
        statements.append(statement)
    return statements


def ensure_tables(conn: Any) -> None:
    """Create the five tables, and copy existing YouTube and GPU rows, when they are not there yet.

    The database is asked each time rather than a flag kept in this process: callers run this inside a savepoint, and
    a rollback there takes the new tables away again while a flag would still say they exist.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('bronze.batch_job_run_step') IS NOT NULL")
        row = cur.fetchone()
        if row and row[0]:
            return
        for statement in statements_from_migration(migration_path().read_text(encoding="utf-8")):
            cur.execute(statement)


def upsert_parent(
    conn: Any,
    *,
    source_ref: str,
    job_kind: str,
    command: str | None,
    status: str,
    started_at: datetime | None,
    finished_at: datetime | None,
    duration_seconds: float | None,
    exit_code: int | None,
) -> str:
    """Insert or update the parent row. Returns its ``id``."""
    if job_kind not in JOB_KINDS:
        raise ValueError(f"unknown job_kind {job_kind!r}")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.batch_job_run (
                id, source_ref, job_kind, command, status,
                started_at, finished_at, duration_seconds, exit_code
            ) VALUES (
                %(id)s, %(source_ref)s, %(job_kind)s, %(command)s, %(status)s,
                %(started_at)s, %(finished_at)s, %(duration_seconds)s, %(exit_code)s
            )
            ON CONFLICT (source_ref) DO UPDATE SET
                job_kind = EXCLUDED.job_kind,
                command = EXCLUDED.command,
                status = EXCLUDED.status,
                started_at = EXCLUDED.started_at,
                finished_at = EXCLUDED.finished_at,
                duration_seconds = EXCLUDED.duration_seconds,
                exit_code = EXCLUDED.exit_code
            RETURNING id::text
            """,
            {
                "id": str(uuid.uuid4()),
                "source_ref": source_ref,
                "job_kind": job_kind,
                "command": scrub(command) if command else command,
                "status": status or "unknown",
                "started_at": started_at,
                "finished_at": finished_at,
                "duration_seconds": duration_seconds,
                "exit_code": exit_code,
            },
        )
        row = cur.fetchone()
    if not row or row[0] is None:
        raise RuntimeError(f"batch_job_run upsert returned no id for {source_ref}")
    return str(row[0])


def record_youtube(
    conn: Any,
    *,
    batch_id: str,
    step: str,
    status: str,
    started_at: Any,
    finished_at: Any,
    updated_at: Any,
    config: Mapping[str, Any] | None,
    summary: Mapping[str, Any] | None,
    payload: Mapping[str, Any],
    exit_code: int | None = None,
) -> str:
    """Parent plus ``batch_job_run_youtube``. Duration comes from the two clocks."""
    ensure_tables(conn)
    started = parse_instant(started_at)
    finished = parse_instant(finished_at)
    run_id = upsert_parent(
        conn,
        source_ref=f"youtube:{batch_id}",
        job_kind="youtube",
        command=None,
        status=status or "running",
        started_at=started,
        finished_at=finished,
        duration_seconds=duration_from_bounds(started, finished),
        exit_code=exit_code,
    )
    updated = parse_instant(updated_at) or datetime.now(UTC)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.batch_job_run_youtube (
                batch_job_run_id, batch_id, step, updated_at, config, summary, payload
            ) VALUES (
                %(run_id)s::uuid, %(batch_id)s, %(step)s, %(updated_at)s,
                %(config)s::jsonb, %(summary)s::jsonb, %(payload)s::jsonb
            )
            ON CONFLICT (batch_job_run_id) DO UPDATE SET
                batch_id = EXCLUDED.batch_id,
                step = EXCLUDED.step,
                updated_at = EXCLUDED.updated_at,
                config = EXCLUDED.config,
                summary = EXCLUDED.summary,
                payload = EXCLUDED.payload
            """,
            {
                "run_id": run_id,
                "batch_id": batch_id,
                "step": (step or "")[:32],
                "updated_at": updated,
                "config": json.dumps(dict(config or {}), default=str),
                "summary": json.dumps(dict(summary or {}), default=str),
                "payload": json.dumps(dict(payload), default=str),
            },
        )
    return run_id


def record_gpu(conn: Any, row: Mapping[str, Any]) -> str | None:
    """Parent plus ``batch_job_run_gpu`` for one GPU log row. Skips a row with no id."""
    gpu_run_id = _text(row.get("gpu_run_id"))
    if not gpu_run_id:
        return None
    ensure_tables(conn)
    started = parse_instant(row.get("started_at"))
    finished = parse_instant(row.get("ended_at"))
    duration = duration_from_bounds(started, finished)
    if duration is None and row.get("wall_seconds") is not None:
        try:
            duration = float(row["wall_seconds"])
        except (TypeError, ValueError):
            duration = None
    run_id = upsert_parent(
        conn,
        source_ref=f"gpu:{gpu_run_id}",
        job_kind="gpu",
        command=None,
        status="completed",
        started_at=started,
        finished_at=finished,
        duration_seconds=duration,
        exit_code=None,
    )
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.batch_job_run_gpu (
                batch_job_run_id, gpu_run_id, step_name, gpu_count, gpu_name, gpu_hours,
                gpu_sample_count, avg_gpu_utilization_pct, max_gpu_memory_used_mb, energy_wh,
                video_id, jurisdiction_id, run_id, host_name
            ) VALUES (
                %(run_id)s::uuid, %(gpu_run_id)s::uuid, %(step_name)s, %(gpu_count)s, %(gpu_name)s,
                %(gpu_hours)s, %(gpu_sample_count)s, %(avg_gpu_utilization_pct)s,
                %(max_gpu_memory_used_mb)s, %(energy_wh)s, %(video_id)s, %(jurisdiction_id)s,
                %(run_id_label)s, %(host_name)s
            )
            ON CONFLICT (batch_job_run_id) DO UPDATE SET
                gpu_run_id = EXCLUDED.gpu_run_id,
                step_name = EXCLUDED.step_name,
                gpu_count = EXCLUDED.gpu_count,
                gpu_name = EXCLUDED.gpu_name,
                gpu_hours = EXCLUDED.gpu_hours,
                gpu_sample_count = EXCLUDED.gpu_sample_count,
                avg_gpu_utilization_pct = EXCLUDED.avg_gpu_utilization_pct,
                max_gpu_memory_used_mb = EXCLUDED.max_gpu_memory_used_mb,
                energy_wh = EXCLUDED.energy_wh,
                video_id = EXCLUDED.video_id,
                jurisdiction_id = EXCLUDED.jurisdiction_id,
                run_id = EXCLUDED.run_id,
                host_name = EXCLUDED.host_name
            """,
            {
                "run_id": run_id,
                "gpu_run_id": gpu_run_id,
                "step_name": _text(row.get("step_name")) or "gpu",
                "gpu_count": _int(row.get("gpu_count")) or 0,
                "gpu_name": _text(row.get("gpu_name")),
                "gpu_hours": _float(row.get("gpu_hours")) or 0.0,
                "gpu_sample_count": _int(row.get("gpu_sample_count")),
                "avg_gpu_utilization_pct": _float(row.get("avg_gpu_utilization_pct")),
                "max_gpu_memory_used_mb": _float(row.get("max_gpu_memory_used_mb")),
                "energy_wh": _float(row.get("energy_wh")),
                "video_id": _text(row.get("video_id")),
                "jurisdiction_id": _text(row.get("jurisdiction_id")),
                "run_id_label": _text(row.get("run_id")),
                "host_name": _text(row.get("host_name")),
            },
        )
    return run_id


def record_gpu_rows(conn: Any, rows: Sequence[Mapping[str, Any]]) -> int:
    """Copy GPU log rows onto the parent and subtype. Returns how many were written."""
    written = 0
    for row in rows:
        if record_gpu(conn, row):
            written += 1
    return written


def record_plain(
    conn: Any,
    *,
    source_ref: str,
    job_kind: str,
    command: str | None,
    status: str,
    started_at: Any,
    finished_at: Any,
    exit_code: int | None,
) -> str:
    """A load or deploy run with no subtype. Duration comes from the two clocks."""
    ensure_tables(conn)
    started = parse_instant(started_at)
    finished = parse_instant(finished_at)
    return upsert_parent(
        conn,
        source_ref=source_ref,
        job_kind=job_kind,
        command=command,
        status=status or "unknown",
        started_at=started,
        finished_at=finished,
        duration_seconds=duration_from_bounds(started, finished),
        exit_code=exit_code,
    )


def record_dbt(
    conn: Any,
    *,
    source_ref: str,
    command: str | None,
    status: str,
    started_at: Any,
    finished_at: Any,
    exit_code: int | None,
    run_results: Mapping[str, Any] | None = None,
    selector: str | None = None,
    target_name: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Parent, ``batch_job_run_dbt``, and one step per node.

    ``command`` is the full command line and stays on the parent. Selector,
    target, invocation id, and project dir stay on the subtype.
    """
    ensure_tables(conn)
    fields = dbt_fields_from_run_results(run_results)
    started = parse_instant(started_at) or fields["started_at"]
    finished = parse_instant(finished_at) or fields["finished_at"]
    duration = duration_from_bounds(started, finished)
    if duration is None:
        duration = fields["elapsed_time"]
    full_command = (command or "").strip() or fields["invocation_command"]
    run_id = upsert_parent(
        conn,
        source_ref=source_ref,
        job_kind="dbt",
        command=full_command,
        status=status or "unknown",
        started_at=started,
        finished_at=finished,
        duration_seconds=duration,
        exit_code=exit_code,
    )
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.batch_job_run_dbt (
                batch_job_run_id, selector, target_name, invocation_id, project_dir
            ) VALUES (
                %(run_id)s::uuid, %(selector)s, %(target_name)s, %(invocation_id)s, %(project_dir)s
            )
            ON CONFLICT (batch_job_run_id) DO UPDATE SET
                selector = EXCLUDED.selector,
                target_name = EXCLUDED.target_name,
                invocation_id = EXCLUDED.invocation_id,
                project_dir = EXCLUDED.project_dir
            """,
            {
                "run_id": run_id,
                "selector": fields["selector"] or selector,
                "target_name": fields["target_name"] or target_name,
                "invocation_id": fields["invocation_id"],
                "project_dir": fields["project_dir"] or project_dir,
            },
        )
    _replace_steps(conn, run_id, fields["steps"])
    return run_id


def fetch_runs(conn: Any, source_refs: Sequence[str]) -> dict[str, dict[str, Any]]:
    """``source_ref`` to duration and, for a dbt run, its node steps.

    Node steps are ordered longest first. Missing tables raise; the caller
    decides whether that is fatal.
    """
    refs = [ref for ref in source_refs if ref]
    if not refs:
        return {}
    found: dict[str, dict[str, Any]] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT source_ref, duration_seconds, status,
                   started_at, finished_at
            FROM bronze.batch_job_run
            WHERE source_ref = ANY(%s)
            """,
            (refs,),
        )
        for source_ref, duration, status, started, finished in cur.fetchall():
            found[str(source_ref)] = {
                "duration_seconds": None if duration is None else float(duration),
                "status": status,
                "started_at": _iso(started),
                "finished_at": _iso(finished),
                "steps": [],
            }
        cur.execute(
            """
            SELECT r.source_ref, s.node_name, s.status, s.started_at, s.finished_at,
                   s.duration_seconds
            FROM bronze.batch_job_run r
            JOIN bronze.batch_job_run_step s ON s.batch_job_run_id = r.id
            WHERE r.source_ref = ANY(%s)
            ORDER BY s.duration_seconds DESC NULLS LAST, s.node_name
            """,
            (refs,),
        )
        for source_ref, node_name, status, started, finished, duration in cur.fetchall():
            bucket = found.setdefault(
                str(source_ref),
                {
                    "duration_seconds": None,
                    "status": None,
                    "started_at": None,
                    "finished_at": None,
                    "steps": [],
                },
            )
            bucket["steps"].append(
                {
                    "node_name": node_name,
                    "status": status,
                    "started_at": _iso(started),
                    "finished_at": _iso(finished),
                    "duration_seconds": None if duration is None else float(duration),
                }
            )
    return found


def try_record_orchestrator_step(
    *,
    job_id: str,
    group: str,
    step_key: str,
    command: str | None,
    status: str,
    started_at: Any,
    finished_at: Any,
    exit_code: int | None,
    argv: Sequence[str] | None = None,
    run_results: Mapping[str, Any] | None = None,
) -> None:
    """Record one Load or Deploy step. Failures are logged and swallowed."""
    if not recording_enabled():
        return
    kind = (group or "deploy").strip().lower()
    if kind not in ("load", "deploy"):
        kind = "deploy"
    tokens = list(argv or [])

    def _write(conn: Any) -> None:
        if step_key.startswith("dbt-"):
            record_dbt(
                conn,
                source_ref=f"dbt:{job_id}:{step_key}",
                command=command,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                exit_code=exit_code,
                run_results=run_results,
                selector=selector_from_argv(tokens),
                target_name=flag_value(tokens, "--target"),
                project_dir=flag_value(tokens, "--project-dir"),
            )
            return
        record_plain(
            conn,
            source_ref=f"{kind}:{job_id}:{step_key}",
            job_kind=kind,
            command=command,
            status=status,
            started_at=started_at,
            finished_at=finished_at,
            exit_code=exit_code,
        )

    _try_write(_write)


def try_record_orchestrator_job(
    *,
    job_id: str,
    group: str,
    command: str | None,
    status: str,
    started_at: Any,
    finished_at: Any,
    exit_code: int | None,
) -> None:
    """Record the Load or Deploy job itself. Failures are logged and swallowed."""
    if not recording_enabled():
        return
    kind = (group or "deploy").strip().lower()
    if kind not in ("load", "deploy"):
        kind = "deploy"

    def _write(conn: Any) -> None:
        record_plain(
            conn,
            source_ref=f"{kind}:{job_id}",
            job_kind=kind,
            command=command,
            status=status,
            started_at=started_at,
            finished_at=finished_at,
            exit_code=exit_code,
        )

    _try_write(_write)


def load_run_results(path: Path, started_epoch: float | None) -> dict[str, Any] | None:
    """Parse ``run_results.json`` when it is newer than the step that just ran.

    A file left by an earlier dbt invocation is ignored. Returns ``None`` when
    the file is missing, stale, or not a dbt results document.
    """
    try:
        if started_epoch is not None and path.stat().st_mtime < started_epoch - 1:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return None
    return data


def _try_write(write) -> None:
    try:
        import psycopg2

        from core_lib.db import resolve_target_database_url

        conn = psycopg2.connect(resolve_target_database_url(), connect_timeout=5)
    except Exception as exc:  # noqa: BLE001 - recording never fails the job
        logger.warning("batch_job_run not recorded: {}", safe_error(exc))
        return
    try:
        write(conn)
        conn.commit()
    except Exception as exc:  # noqa: BLE001 - recording never fails the job
        conn.rollback()
        logger.warning("batch_job_run not recorded: {}", safe_error(exc))
    finally:
        conn.close()


def _replace_steps(conn: Any, run_id: str, steps: Sequence[Mapping[str, Any]]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM bronze.batch_job_run_step WHERE batch_job_run_id = %s::uuid",
            (run_id,),
        )
        for step in steps:
            cur.execute(
                """
                INSERT INTO bronze.batch_job_run_step (
                    id, batch_job_run_id, node_name, status,
                    started_at, finished_at, duration_seconds
                ) VALUES (
                    %(id)s::uuid, %(run_id)s::uuid, %(node_name)s, %(status)s,
                    %(started_at)s, %(finished_at)s, %(duration_seconds)s
                )
                ON CONFLICT (batch_job_run_id, node_name) DO UPDATE SET
                    status = EXCLUDED.status,
                    started_at = EXCLUDED.started_at,
                    finished_at = EXCLUDED.finished_at,
                    duration_seconds = EXCLUDED.duration_seconds
                """,
                {
                    "id": str(uuid.uuid4()),
                    "run_id": run_id,
                    "node_name": step["node_name"],
                    "status": step["status"],
                    "started_at": step.get("started_at"),
                    "finished_at": step.get("finished_at"),
                    "duration_seconds": step.get("duration_seconds"),
                },
            )


def _steps_from_results(results: Any) -> list[dict[str, Any]]:
    if not isinstance(results, list):
        return []
    steps: list[dict[str, Any]] = []
    for node in results:
        if not isinstance(node, Mapping):
            continue
        name = _text(node.get("unique_id"))
        if not name:
            continue
        timing = node.get("timing") if isinstance(node.get("timing"), list) else []
        started = None
        finished = None
        if timing and isinstance(timing[0], Mapping):
            started = parse_instant(timing[0].get("started_at"))
        if timing and isinstance(timing[-1], Mapping):
            finished = parse_instant(timing[-1].get("completed_at"))
        duration = duration_from_bounds(started, finished)
        if duration is None:
            duration = _float(node.get("execution_time"))
        steps.append(
            {
                "node_name": name,
                "status": _text(node.get("status")) or "unknown",
                "started_at": started,
                "finished_at": finished,
                "duration_seconds": duration,
            }
        )
    return steps


def _selector_from_args(args: Mapping[str, Any]) -> str | None:
    selected = args.get("select")
    if isinstance(selected, list):
        parts = [str(item).strip() for item in selected if str(item).strip()]
        if parts:
            return " ".join(parts)
    text = _text(selected)
    if text:
        return text
    named = _text(args.get("selector"))
    if named:
        return named
    return _text(args.get("macro"))


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    text = str(value).strip()
    return text or None
