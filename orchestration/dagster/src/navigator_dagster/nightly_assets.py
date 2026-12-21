"""Dagster assets, jobs, and schedules wrapping the existing nightly CLI jobs.

All schedules default to ``DefaultScheduleStatus.STOPPED`` so running ``dagster dev``
never double-runs jobs alongside the active ``systemd`` user timers.
"""

from collections.abc import Sequence
import os
import subprocess

from dagster import (
    AssetExecutionContext,
    AssetSelection,
    Config,
    DefaultScheduleStatus,
    MaterializeResult,
    ScheduleDefinition,
    asset,
    define_asset_job,
)

from navigator_dagster.settings import repo_root, runner_python


class NightlyJobConfig(Config):
    """Shared runtime config for wrapped CLI jobs."""

    dry_run: bool = False


def _run_module(
    context: AssetExecutionContext,
    module: str,
    args: Sequence[str] = (),
    *,
    dry_run: bool = False,
    allow_failure: bool = False,
) -> int:
    """Run ``<repo>/.venv/bin/python -m <module> <args...>`` and stream output."""
    root = repo_root()
    python_bin = runner_python(root)
    cmd = [python_bin, "-m", module, *args]
    rendered = " ".join(cmd)

    if dry_run or os.environ.get("OPEN_NAVIGATOR_DRY_RUN") == "1":
        context.log.info("dry-run: %s (cwd=%s)", rendered, root)
        return 0

    context.log.info("Running: %s (cwd=%s)", rendered, root)
    proc = subprocess.Popen(
        cmd,
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        context.log.info(line.rstrip())
    return_code = proc.wait()

    if return_code != 0 and not allow_failure:
        raise RuntimeError(f"Command failed (exit {return_code}): {rendered}")
    if return_code != 0:
        context.log.warning("Allowed non-zero exit %s for: %s", return_code, rendered)
    return return_code


@asset(
    group_name="nightly_pipeline",
    description="Gemini free-key audio pass (#3973), followed by loading finished transcript turns.",
)
def gemini_free_daily(
    context: AssetExecutionContext, config: NightlyJobConfig
) -> MaterializeResult:
    rc_pass = _run_module(
        context,
        "llm.gemini.free_daily",
        ["--meetings", "data/cache/gemini_free_daily/meetings.json"],
        dry_run=config.dry_run,
    )
    rc_load = _run_module(
        context,
        "llm.claude.load_pass2",
        ["--pass1-unread"],
        dry_run=config.dry_run,
        allow_failure=True,
    )
    return MaterializeResult(
        metadata={"free_daily_exit": rc_pass, "load_pass2_exit": rc_load}
    )


@asset(
    group_name="nightly_pipeline",
    description="Pull new Open Publica meetings and transcripts (#4206), then run speaker naming (#4892).",
)
def openpublica_nightly_pull(
    context: AssetExecutionContext, config: NightlyJobConfig
) -> MaterializeResult:
    rc_pull = _run_module(
        context,
        "ingestion.openpublica.load",
        ["--nightly"],
        dry_run=config.dry_run,
    )
    rc_speakers = _run_module(
        context,
        "ingestion.openpublica.speaker_names",
        dry_run=config.dry_run,
        allow_failure=True,
    )
    return MaterializeResult(
        metadata={"pull_exit": rc_pull, "speaker_names_exit": rc_speakers}
    )


@asset(
    group_name="nightly_pipeline",
    deps=[openpublica_nightly_pull],
    description="Rebuild named Open Publica serving models via hosting.dbt_guard (#4231).",
)
def openpublica_nightly_dbt(
    context: AssetExecutionContext, config: NightlyJobConfig
) -> MaterializeResult:
    args = ["--dry-run"] if config.dry_run else []
    rc = _run_module(context, "hosting.openpublica_nightly_build", args)
    return MaterializeResult(metadata={"exit_code": rc})


@asset(
    group_name="nightly_pipeline",
    deps=[openpublica_nightly_dbt],
    description="Tag new transcripts with topics and append the weekly edition (#4582).",
)
def topic_nightly(
    context: AssetExecutionContext, config: NightlyJobConfig
) -> MaterializeResult:
    args = ["--dry-run"] if config.dry_run else []
    rc = _run_module(context, "hosting.topic_nightly", args)
    return MaterializeResult(metadata={"exit_code": rc})


@asset(
    group_name="nightly_pipeline",
    deps=[topic_nightly, gemini_free_daily],
    description="Build today's coverage snapshot and email the owner (#4445).",
)
def coverage_report(
    context: AssetExecutionContext, config: NightlyJobConfig
) -> MaterializeResult:
    rc = _run_module(
        context,
        "core_lib.coverage_report",
        ["--send"],
        dry_run=config.dry_run,
    )
    return MaterializeResult(metadata={"exit_code": rc})


NIGHTLY_ASSETS = [
    gemini_free_daily,
    openpublica_nightly_pull,
    openpublica_nightly_dbt,
    topic_nightly,
    coverage_report,
]

gemini_free_daily_job = define_asset_job(
    name="gemini_free_daily_job",
    selection=AssetSelection.assets(gemini_free_daily),
)

openpublica_nightly_job = define_asset_job(
    name="openpublica_nightly_job",
    selection=AssetSelection.assets(openpublica_nightly_pull, openpublica_nightly_dbt),
)

topic_nightly_job = define_asset_job(
    name="topic_nightly_job",
    selection=AssetSelection.assets(topic_nightly),
)

coverage_report_job = define_asset_job(
    name="coverage_report_job",
    selection=AssetSelection.assets(coverage_report),
)

NIGHTLY_JOBS = [
    gemini_free_daily_job,
    openpublica_nightly_job,
    topic_nightly_job,
    coverage_report_job,
]

gemini_free_daily_schedule = ScheduleDefinition(
    name="gemini_free_daily_schedule",
    job=gemini_free_daily_job,
    cron_schedule="30 0 * * *",
    execution_timezone="America/Los_Angeles",
    default_status=DefaultScheduleStatus.STOPPED,
)

openpublica_nightly_schedule = ScheduleDefinition(
    name="openpublica_nightly_schedule",
    job=openpublica_nightly_job,
    cron_schedule="0 3 * * *",
    execution_timezone="America/Chicago",
    default_status=DefaultScheduleStatus.STOPPED,
)

topic_nightly_schedule = ScheduleDefinition(
    name="topic_nightly_schedule",
    job=topic_nightly_job,
    cron_schedule="30 5 * * *",
    execution_timezone="America/Chicago",
    default_status=DefaultScheduleStatus.STOPPED,
)

coverage_report_schedule = ScheduleDefinition(
    name="coverage_report_schedule",
    job=coverage_report_job,
    cron_schedule="30 7 * * *",
    execution_timezone="America/Chicago",
    default_status=DefaultScheduleStatus.STOPPED,
)

NIGHTLY_SCHEDULES = [
    gemini_free_daily_schedule,
    openpublica_nightly_schedule,
    topic_nightly_schedule,
    coverage_report_schedule,
]
