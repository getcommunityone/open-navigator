"""Read new agendas, minutes and upcoming meetings from the meeting platforms every night (#5725).

They arrived only when a person started the platform reader. This command runs from ``platform-nightly.timer``
(``packages/hosting/systemd/``) each night, on the local warehouse only:

1. **The read**: ``python -m scrapers.platforms.run --due --apply`` as a child of this interpreter. It asks the portals
   due tonight, stops starting new ones after ``--max-minutes``, and writes into bronze without emptying a held value.
2. ``dbt parse``, refuse if any model in ``NIGHTLY_MODELS`` is tagged ``protected_after_drop``, count their rows,
   ``dbt build --select <NIGHTLY_MODELS>`` through ``hosting.dbt_guard`` (which republishes the ``public`` views), and
   count again. A table that lost more than 10% of its rows is reported as a failure.
3. Moves the local API's data version (``hosting.warm_api``), so the site drops its cached answers.

A read that fails, or reaches no portal, still builds what was landed and then counts as a failure. The dbt step waits
up to an hour for another build, then skips the night. It never names a dbt target, so it can't publish to Neon or
Lakebase. A failure, a skipped night or a stop from systemd writes the run's line and then sends a job alert through
ntfy with the step name and time only, never log text. Each run appends one JSON line to
``data/cache/platform_nightly/runs.jsonl``, which the daily brief reads.

    python -m hosting.platform_nightly
    python -m hosting.platform_nightly --dry-run
    python -m hosting.platform_nightly --max-minutes 30

Docs: ``web_docs/docs/development/meeting-platform-readers.md`` and ``start-all.md`` ("Nightly timers").
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from loguru import logger

from hosting import dbt_guard, news_nightly, nightly_guard
from hosting.topic_nightly import (
    Stopped,
    _alert,
    _clear_cache,
    _on_sigterm,
    _run_guarded,
    load_env,
    repo_root,
    run_stoppable,
)

#: The tables rebuilt after the read, by name. Never a ``+model`` walk. The staging view they read,
#: ``stg_bronze_platform_meeting``, reads bronze directly and needs no build.
#:
#: Not here: ``event_meeting_document``, the list of agenda and minutes files. It is tagged ``protected_after_drop``
#: (#1825), so only the owner can release it for a nightly build. ``meeting_official_document`` reads it and is rebuilt
#: later the same night by ``hosting.topic_nightly`` (PR #5733), so don't add that here.
NIGHTLY_MODELS: tuple[str, ...] = (
    "platform_meeting",
    "place_platform_meeting",  # a place's meeting list
    "upcoming_meeting",  # a place's "Coming up" list
)

#: Minutes the read may start new portals. Those already started finish.
MAX_MINUTES = 90.0

#: Minutes the build waits for another dbt build before the night is skipped.
WAIT_MINUTES = 60.0

EXIT_OK = 0
EXIT_FAIL = 1

RUNS_FILE = Path("data") / "cache" / "platform_nightly" / "runs.jsonl"
#: What the reader writes about its run, read back by this job.
READ_SUMMARY = Path("data") / "cache" / "platform_nightly" / "last_read.json"

#: Where ``dbt parse`` writes this run's manifest, so it never overwrites ``target/`` under a build that is running.
PARSE_TARGET = Path("target") / "platform_nightly"

# The news job's helpers, with this job's manifest folder and run file.
_parse = partial(news_nightly._parse, parse_target=PARSE_TARGET)
_protected = partial(news_nightly._protected, parse_target=PARSE_TARGET)
_count = partial(news_nightly._count, parse_target=PARSE_TARGET)
_write_record = partial(news_nightly._write_record, runs_file=RUNS_FILE)

#: This job's record field, and the reader's summary key it comes from.
READ_FIELDS: dict[str, str] = {
    "portals_due": "portals_due",
    "portals_asked": "portals_asked",
    "portals_read": "portals_read",
    "portals_refused": "refused",
    "portals_errors": "errors",
    "portals_left": "portals_left",
    "meetings_new": "meetings_new",
    "agenda_links_new": "agenda_links_new",
    "minutes_links_new": "minutes_links_new",
    "upcoming_meetings_read": "upcoming_meetings_read",
}


@dataclass
class RunRecord:
    started_at: str
    finished_at: str | None = None
    status: str = "running"  # ok | skipped | failed
    failed_step: str | None = None
    exit_code: int | None = None
    minutes: float | None = None
    portals_due: int | None = None
    portals_asked: int | None = None
    portals_read: int | None = None
    portals_refused: int | None = None
    portals_errors: int | None = None
    portals_left: int | None = None
    platforms_stopped: list[str] = field(default_factory=list)
    meetings_new: int | None = None
    agenda_links_new: int | None = None
    minutes_links_new: int | None = None
    upcoming_meetings_read: int | None = None
    steps: dict[str, float] = field(default_factory=dict)  # step name → minutes
    counts_before: dict[str, int | None] = field(default_factory=dict)
    counts_after: dict[str, int | None] = field(default_factory=dict)
    shrunk: list[str] = field(default_factory=list)


def read_runs(root: Path) -> list[dict]:
    return news_nightly.read_runs(root, RUNS_FILE)


def read_args(max_minutes: float, summary_file: Path) -> list[str]:
    return [
        "-m", "scrapers.platforms.run", "--due", "--apply",
        "--max-minutes", f"{max_minutes:g}", "--summary-file", str(summary_file),
    ]


def _read_due(root: Path, max_minutes: float) -> tuple[int, dict | None]:
    """Run the reader on the local warehouse; returns its exit code and what it says it did."""
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    summary = root / READ_SUMMARY
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.unlink(missing_ok=True)  # never last night's numbers
    # The reader takes SURVEY_DATABASE_URL first, so it writes where this job counts; never on the command line.
    env = {**os.environ, "SURVEY_DATABASE_URL": url}
    code = run_stoppable([sys.executable, *read_args(max_minutes, summary)], cwd=root, env=env)
    try:
        return code, json.loads(summary.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return code, None


def read_problem(code: int, due: Mapping | None) -> str | None:
    """Why the read counts as failed, or None."""
    if code != 0:
        return f"the reader exited {code}"
    if due is None:
        return "the reader left no summary"
    if due.get("network_down"):
        return "the network looks down"
    if due.get("portals_due") and not due.get("portals_read"):
        return "no portal was read"
    return None


def build_args() -> list[str]:
    return ["build", "--select", *NIGHTLY_MODELS, "--indirect-selection", "buildable"]


def run_platform_nightly(
    *,
    root: Path | None = None,
    max_minutes: float = MAX_MINUTES,
    max_shrink: float = nightly_guard.DEFAULT_MAX_SHRINK,
    dry_run: bool = False,
    read: Callable[[Path, float], tuple[int, dict | None]] = _read_due,
    run_guarded: Callable[..., int] = _run_guarded,
    parse: Callable[[Path], int] = _parse,
    protected: Callable[[Path, Sequence[str]], list[str]] = _protected,
    count: Callable[[Path, Sequence[str]], Mapping[str, int | None]] = _count,
    clear_cache: Callable[[], bool] = _clear_cache,
    alert: Callable[[str, str], None] = _alert,
    write_record: Callable[[Path, RunRecord], None] = _write_record,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """One night's run. Build lock still busy after the wait → skipped (exit 0, with an alert). A failure or stop →
    alert, exit 1.
    """
    checkout = root or repo_root()
    project = checkout / "dbt_project"
    if not (project / "dbt_project.yml").is_file():
        logger.error("No dbt project at {}", project)
        return EXIT_FAIL
    if dry_run:
        logger.info("dry-run: python {}", " ".join(read_args(max_minutes, checkout / READ_SUMMARY)))
        logger.info("dry-run: dbt parse; refuse if any listed model is protected_after_drop")
        logger.info("dry-run: dbt {}", " ".join(build_args()))
        logger.info("dry-run: counts before/after (max shrink {:.0%}), then clear the API cache", max_shrink)
        return EXIT_OK

    started = clock()
    record = RunRecord(started_at=now().isoformat(timespec="seconds"))

    def finish(status: str, step: str | None = None, code: int | None = None) -> None:
        record.status, record.failed_step, record.exit_code = status, step, code
        record.minutes = round((clock() - started) / 60, 1)
        record.finished_at = now().isoformat(timespec="seconds")
        write_record(checkout, record)

    def tell(status: str, step: str, code: int | None) -> None:
        alert(
            f"platform-nightly {status}",
            f"Step {step} {status} at {now().astimezone().strftime('%H:%M')} after {record.minutes} minutes"
            + (f" (exit {code})." if code is not None else "."),
        )

    def fail(step: str, code: int | None, why: str) -> int:
        logger.error("Platform nightly failed at {}: {}", step, why)
        finish("failed", step, code)  # the record first: an alert problem must not lose it
        tell("failed", step, code)
        return EXIT_FAIL

    step = "read"
    try:
        step_started = clock()
        try:
            read_code, due = read(checkout, max_minutes)
            problem = read_problem(read_code, due)
        except Exception as exc:  # noqa: BLE001 — logged by type only; what was landed is still built
            read_code, due, problem = None, None, f"the reader did not start ({type(exc).__name__})"
        record.steps["read"] = round((clock() - step_started) / 60, 1)
        if due:
            for name, key in READ_FIELDS.items():
                setattr(record, name, due.get(key))
            record.platforms_stopped = list(due.get("platforms_stopped") or [])
        if problem:
            logger.error("The read failed: {}. Building what was landed.", problem)
        read_exit = read_code or None

        step = "parse"
        code = parse(project)
        if code != 0:
            return fail(step, code, f"dbt parse exit {code}")
        step = "check"
        try:
            held = protected(project, NIGHTLY_MODELS)
        except (OSError, ValueError) as exc:
            return fail(step, None, f"can't read the manifest ({type(exc).__name__})")
        if held:
            return fail(step, None, "tagged protected_after_drop: " + ", ".join(held))

        step = "counts"
        try:  # no build without the row counts it is checked against
            record.counts_before = dict(count(project, NIGHTLY_MODELS))
        except Exception as exc:  # noqa: BLE001 — logged by type only
            return fail(step, None, f"row counts before failed ({type(exc).__name__})")

        step, step_started = "build", clock()
        code = run_guarded(build_args(), cwd=project, wait_minutes=WAIT_MINUTES)
        record.steps["build"] = round((clock() - step_started) / 60, 1)
        if code == dbt_guard.EXIT_BUSY:
            logger.warning("Platform nightly skipped the build: another dbt build held the lock for {:.0f} minutes. "
                           "The meetings are in bronze; the next run publishes them.", WAIT_MINUTES)
            if problem:
                return fail("read", read_exit, problem)
            finish("skipped", step)
            tell("skipped", step, None)
            return EXIT_OK
        if code != 0:
            return fail(step, code, f"dbt build exit {code}")

        step = "counts"
        try:
            record.counts_after = dict(count(project, NIGHTLY_MODELS))
        except Exception as exc:  # noqa: BLE001
            clear_cache()
            return fail(step, None, f"row counts after failed ({type(exc).__name__})")
        shrunk = nightly_guard.shrunk_tables(record.counts_before, record.counts_after, max_shrink)
        record.shrunk = [s.describe() for s in shrunk]
        for line in record.shrunk:
            logger.error("Shrank: {}", line)

        step = "cache"
        if not clear_cache():
            logger.warning("API cache version not moved (is the API local and running?)")

        if shrunk:
            return fail("counts", None, f"{len(shrunk)} table(s) shrank more than {max_shrink:.0%}")
        if problem:
            return fail("read", read_exit, problem)
    except Stopped as exc:
        return fail(step, None, f"stopped ({exc})")

    finish("ok")
    logger.success(
        "Platform nightly done in {:.1f} minutes: {} portals read, {} new meetings",
        record.minutes, record.portals_read or 0, record.meetings_new or 0,
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hosting.platform_nightly",
        description="Read the meeting platforms due tonight, then rebuild the meeting lists (#5725).",
    )
    parser.add_argument(
        "--max-minutes",
        type=float,
        default=MAX_MINUTES,
        help=f"minutes the read may start new portals (default {MAX_MINUTES:.0f}; 0 = no limit)",
    )
    parser.add_argument(
        "--max-shrink",
        type=float,
        default=nightly_guard.DEFAULT_MAX_SHRINK,
        help="share of rows a table may lose before the run counts as failed (default 0.10)",
    )
    parser.add_argument("--root", type=Path, help="checkout that holds dbt_project/ (default: found from here)")
    parser.add_argument("--dry-run", action="store_true", help="print the steps; run nothing")
    opts = parser.parse_args(argv)
    if not opts.dry_run:
        try:
            load_env(opts.root or repo_root())
        except FileNotFoundError as exc:
            logger.error("Not a checkout: {}", exc)
            return EXIT_FAIL
        signal.signal(signal.SIGTERM, _on_sigterm)
        signal.signal(signal.SIGINT, _on_sigterm)
    return run_platform_nightly(
        root=opts.root, max_minutes=opts.max_minutes, max_shrink=opts.max_shrink, dry_run=opts.dry_run
    )


if __name__ == "__main__":
    raise SystemExit(main())
