"""Parent, subtype, and step rows for batch_job_run (#3640)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from core_lib.batch_job_run import (
    dbt_fields_from_run_results,
    duration_from_bounds,
    ensure_tables,
    flag_value,
    migration_path,
    record_dbt,
    record_gpu,
    record_youtube,
    screen_elapsed,
    scrub,
    selector_from_argv,
    statements_from_migration,
)
from core_lib.db import dsn_host, resolve_target_database_url

STARTED = datetime(2026, 12, 14, 21, 47, tzinfo=UTC)
FINISHED = STARTED + timedelta(minutes=40)


class _FakeConn:
    """Just enough of a connection for ``ensure_tables``: whether the tables exist, and what was run."""

    def __init__(self):
        self.exists = False
        self.ran: list[str] = []

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, _params=None):
        self.ran.append(sql)
        if "CREATE TABLE" in sql:
            self.exists = True

    def fetchone(self):
        return (self.exists,)


def test_tables_are_made_again_after_a_rollback():
    """A rollback to a savepoint removes the new tables, so the next call must create them, not trust a flag."""
    conn = _FakeConn()
    ensure_tables(conn)
    assert any("CREATE TABLE" in s for s in conn.ran)
    conn.ran.clear()
    ensure_tables(conn)
    assert not any("CREATE TABLE" in s for s in conn.ran)
    conn.exists = False  # the savepoint was rolled back
    ensure_tables(conn)
    assert any("CREATE TABLE" in s for s in conn.ran)


def test_a_stored_command_has_no_password():
    command = "load --dsn postgresql://me:" + "hunter2" + "@db/x password=" + "hunter2"
    assert "hunter2" not in scrub(command)
    assert scrub("dbt build --select jurisdictions") == "dbt build --select jurisdictions"


def test_duration_is_the_clock_difference():
    assert duration_from_bounds(STARTED, FINISHED) == 2400.0
    assert duration_from_bounds(STARTED, None) is None
    assert duration_from_bounds(None, FINISHED) is None


def test_screen_uses_the_stored_duration_and_leaves_a_gap_empty():
    assert screen_elapsed(2400.0, 1.0) == 2400.0
    assert screen_elapsed(None, 12.5) == 12.5
    assert screen_elapsed(None, None) is None


def test_dbt_selector_and_target_are_not_the_full_command():
    argv = [
        "/opt/dbt/bin/dbt",
        "run",
        "--project-dir",
        "dbt_project",
        "--select",
        "jurisdiction_state_aggregate",
        "stg_youtube__event",
        "--target",
        "dev",
    ]
    assert selector_from_argv(argv) == "jurisdiction_state_aggregate stg_youtube__event"
    assert flag_value(argv, "--target") == "dev"
    assert flag_value(argv, "--project-dir") == "dbt_project"
    command = " ".join(argv)
    assert "jurisdiction_state_aggregate" in command
    assert command != selector_from_argv(argv)


def test_run_results_split_subtype_fields_from_node_steps():
    started = "2026-12-14T21:47:00+00:00"
    finished = "2026-12-14T22:27:00+00:00"
    fields = dbt_fields_from_run_results(
        {
            "metadata": {
                "invocation_id": "inv-1",
                "invocation_started_at": started,
                "generated_at": finished,
            },
            "elapsed_time": 2400.0,
            "args": {
                "select": ["jurisdiction_state_aggregate"],
                "target": "neon",
                "project_dir": "dbt_project",
                "invocation_command": "dbt build --select jurisdiction_state_aggregate --target neon",
            },
            "results": [
                {
                    "unique_id": "model.open_navigator.jurisdiction_state_aggregate",
                    "status": "success",
                    "execution_time": 2400.0,
                    "timing": [
                        {"name": "compile", "started_at": started, "completed_at": "2026-12-14T21:47:02+00:00"},
                        {"name": "execute", "started_at": "2026-12-14T21:47:02+00:00", "completed_at": finished},
                    ],
                }
            ],
        }
    )
    assert fields["selector"] == "jurisdiction_state_aggregate"
    assert fields["target_name"] == "neon"
    assert fields["invocation_id"] == "inv-1"
    assert fields["project_dir"] == "dbt_project"
    assert "invocation_command" not in fields["selector"]
    assert len(fields["steps"]) == 1
    step = fields["steps"][0]
    assert step["node_name"] == "model.open_navigator.jurisdiction_state_aggregate"
    assert step["duration_seconds"] == pytest.approx(2400.0)
    assert step["status"] == "success"


def test_migration_creates_the_parent_and_every_subtype():
    sql = migration_path().read_text(encoding="utf-8")
    for name in (
        "bronze.batch_job_run",
        "bronze.batch_job_run_youtube",
        "bronze.batch_job_run_gpu",
        "bronze.batch_job_run_dbt",
        "bronze.batch_job_run_step",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {name}" in sql
    assert "selector" in sql and "invocation_id" in sql and "project_dir" in sql
    # Those dbt fields belong on the subtype, which is created before the step table.
    subtype_at = sql.index("CREATE TABLE IF NOT EXISTS bronze.batch_job_run_dbt")
    step_at = sql.index("CREATE TABLE IF NOT EXISTS bronze.batch_job_run_step")
    assert subtype_at < sql.index("invocation_id") < step_at
    statements = statements_from_migration(sql)
    assert all(not item.upper().startswith("BEGIN") for item in statements)
    assert any("youtube_batch_job_runs" in item for item in statements)
    assert any("bronze_gpu_run" in item for item in statements)


def _local_url() -> str | None:
    try:
        url = resolve_target_database_url()
    except RuntimeError:
        return None
    host = dsn_host(url)
    if not host.startswith(("localhost", "127.0.0.1")):
        return None
    return url


@pytest.fixture
def warehouse():
    url = _local_url()
    if not url:
        pytest.skip("local warehouse is not configured")
    import psycopg2

    conn = psycopg2.connect(url, connect_timeout=5)
    try:
        yield conn
    finally:
        conn.close()


def test_inserts_parent_subtype_and_step_with_duration(warehouse):
    token = uuid.uuid4().hex
    batch_id = f"test-3640-{token}"
    gpu_id = str(uuid.uuid4())
    dbt_ref = f"dbt:test-3640-{token}:dbt-gold"
    command = (
        "dbt build --project-dir dbt_project --select jurisdiction_state_aggregate --target dev"
    )
    try:
        youtube_id = record_youtube(
            warehouse,
            batch_id=batch_id,
            step="captions",
            status="completed",
            started_at=STARTED,
            finished_at=FINISHED,
            updated_at=FINISHED,
            config={"n": 1},
            summary={"elapsed_seconds": 1},
            payload={"batch_id": batch_id, "summary": {"elapsed_seconds": 1}},
        )
        gpu_run = record_gpu(
            warehouse,
            {
                "gpu_run_id": gpu_id,
                "step_name": "whisperx",
                "started_at": STARTED.isoformat(),
                "ended_at": FINISHED.isoformat(),
                "wall_seconds": 1.0,
                "gpu_count": 1,
                "gpu_name": "test",
                "gpu_hours": 2400 / 3600,
                "video_id": None,
                "jurisdiction_id": None,
                "run_id": None,
                "host_name": "test",
            },
        )
        dbt_id = record_dbt(
            warehouse,
            source_ref=dbt_ref,
            command=command,
            status="completed",
            started_at=STARTED,
            finished_at=FINISHED,
            exit_code=0,
            selector="jurisdiction_state_aggregate",
            target_name="dev",
            project_dir="dbt_project",
            run_results={
                "metadata": {"invocation_id": f"inv-{token}"},
                "args": {"target": "dev", "project_dir": "dbt_project"},
                "results": [
                    {
                        "unique_id": "model.open_navigator.jurisdiction_state_aggregate",
                        "status": "success",
                        "execution_time": 2400.0,
                        "timing": [
                            {
                                "name": "execute",
                                "started_at": STARTED.isoformat(),
                                "completed_at": FINISHED.isoformat(),
                            }
                        ],
                    }
                ],
            },
        )
        warehouse.commit()

        with warehouse.cursor() as cur:
            cur.execute(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = 'bronze' AND table_name = 'batch_job_run'
                """
            )
            parent_columns = {row[0] for row in cur.fetchall()}
            assert {"id", "job_kind", "command", "status", "started_at", "finished_at", "duration_seconds", "exit_code"} <= parent_columns
            assert "selector" not in parent_columns
            assert "invocation_id" not in parent_columns
            assert "target_name" not in parent_columns
            assert "project_dir" not in parent_columns

            cur.execute(
                "SELECT duration_seconds, command, job_kind FROM bronze.batch_job_run WHERE id = %s::uuid",
                (dbt_id,),
            )
            duration, stored_command, kind = cur.fetchone()
            assert duration == pytest.approx(2400.0)
            assert stored_command == command
            assert kind == "dbt"

            cur.execute(
                """
                SELECT selector, target_name, invocation_id, project_dir
                FROM bronze.batch_job_run_dbt WHERE batch_job_run_id = %s::uuid
                """,
                (dbt_id,),
            )
            selector, target_name, invocation_id, project_dir = cur.fetchone()
            assert selector == "jurisdiction_state_aggregate"
            assert target_name == "dev"
            assert invocation_id == f"inv-{token}"
            assert project_dir == "dbt_project"

            cur.execute(
                """
                SELECT node_name, duration_seconds, status
                FROM bronze.batch_job_run_step WHERE batch_job_run_id = %s::uuid
                """,
                (dbt_id,),
            )
            node_name, node_duration, node_status = cur.fetchone()
            assert node_name == "model.open_navigator.jurisdiction_state_aggregate"
            assert node_duration == pytest.approx(2400.0)
            assert node_status == "success"

            cur.execute(
                "SELECT duration_seconds FROM bronze.batch_job_run WHERE id = %s::uuid",
                (youtube_id,),
            )
            assert cur.fetchone()[0] == pytest.approx(2400.0)
            cur.execute(
                "SELECT batch_id, step FROM bronze.batch_job_run_youtube WHERE batch_job_run_id = %s::uuid",
                (youtube_id,),
            )
            assert cur.fetchone() == (batch_id, "captions")

            cur.execute(
                "SELECT duration_seconds FROM bronze.batch_job_run WHERE id = %s::uuid",
                (gpu_run,),
            )
            assert cur.fetchone()[0] == pytest.approx(2400.0)
            cur.execute(
                "SELECT step_name FROM bronze.batch_job_run_gpu WHERE batch_job_run_id = %s::uuid",
                (gpu_run,),
            )
            assert cur.fetchone()[0] == "whisperx"
    finally:
        warehouse.rollback()
        with warehouse.cursor() as cur:
            cur.execute(
                """
                DELETE FROM bronze.batch_job_run
                WHERE source_ref IN (%s, %s, %s)
                """,
                (f"youtube:{batch_id}", f"gpu:{gpu_id}", dbt_ref),
            )
        warehouse.commit()
