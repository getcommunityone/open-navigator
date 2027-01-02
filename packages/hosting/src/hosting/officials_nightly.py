"""Read council lists again every night and keep their history (#6065).

Nothing did this on a schedule, so a councilor elected in December was missing in January (#6063), and a past meeting
could only be labelled with today's council. This command runs from ``officials-nightly.timer``
(``packages/hosting/systemd/``), on the local warehouse only:

1. **The council pages due**: ``python -m scrapers.officials.read_pages --due --apply``. A council we can read is read again
   every 7 days where we hold recorded meetings and every 30 elsewhere, those with meetings first. It stops starting new
   places after ``--max-minutes``.
2. **The past**: ``scrapers.officials.archive_history`` reads archive.org's dated copies of a few more council pages, one
   request at a time, until every page has been looked up once.
3. ``dbt parse``, refuse if a listed model is ``protected_after_drop``, count rows, ``dbt build --select <NIGHTLY_MODELS>``
   through ``hosting.dbt_guard``, and count again. A table that lost more than 10% of its rows is a failure.
4. Counts the councils where a member came or went, and moves the local API's data version, so the site drops its cached
   answers.

A failed read doesn't stop the build of what landed, and then the night counts as failed. A failure, a skipped night or a
stop writes the run's line and sends a job alert with the step name and time only. Each run appends one JSON line to
``data/cache/officials_nightly/runs.jsonl``, which the daily brief reads. It never names a dbt target, so it can't publish
to Neon or Lakebase.

    python -m hosting.officials_nightly
    python -m hosting.officials_nightly --dry-run

Docs: ``web_docs/docs/development/official-directory-pages.md`` and ``start-all.md`` ("Nightly timers").
"""

from __future__ import annotations

import argparse
import json
import signal
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from loguru import logger

from hosting import dbt_guard, news_nightly, nightly_guard
from hosting.platform_nightly import OUT_OF_TIME, _run_step
from hosting.topic_nightly import (
    Stopped,
    _alert,
    _clear_cache,
    _on_sigterm,
    _run_guarded,
    load_env,
    repo_root,
)

#: The tables rebuilt after the read, by name. Never a ``+model`` walk.
#: ``contact_official``, ``person_government`` and ``body_membership`` are ``protected_after_drop``, so they stay out: the run
#: counts the councils that changed (``councils_changed``), and a person rebuilds those tables when it isn't 0.
NIGHTLY_MODELS: tuple[str, ...] = ("council_member_term",)

#: Minutes the read may start new places; those already started finish (a place takes at most 2.5 minutes).
MAX_MINUTES = 35.0
READ_GRACE_MINUTES = 5.0
#: Minutes the archive.org step may start new pages, and the minutes after which it is stopped.
ARCHIVE_MINUTES = 15.0
ARCHIVE_GRACE_MINUTES = 5.0
#: The warehouse backup holds the dbt lock until about 1:50 a.m.
WAIT_MINUTES = 90.0

EXIT_OK = 0
EXIT_FAIL = 1
RUNS_FILE = Path("data") / "cache" / "officials_nightly" / "runs.jsonl"
READ_SUMMARY = Path("data") / "cache" / "officials_nightly" / "last_read.json"
PARSE_TARGET = Path("target") / "officials_nightly"

_parse = partial(news_nightly._parse, parse_target=PARSE_TARGET)
_protected = partial(news_nightly._protected, parse_target=PARSE_TARGET)
_count = partial(news_nightly._count, parse_target=PARSE_TARGET)
_write_record = partial(news_nightly._write_record, runs_file=RUNS_FILE)

READ_FIELDS = ("places_due", "places_read", "places_left", "councils_read", "members_found", "refused", "errors")


@dataclass
class RunRecord:
    started_at: str
    finished_at: str | None = None
    status: str = "running"  # ok | skipped | failed
    failed_step: str | None = None
    exit_code: int | None = None
    minutes: float | None = None
    places_due: int | None = None
    places_read: int | None = None
    places_left: int | None = None
    councils_read: int | None = None
    members_found: int | None = None
    refused: int | None = None
    errors: int | None = None
    councils_changed: int | None = None
    out_of_time: list[str] = field(default_factory=list)
    steps: dict[str, float] = field(default_factory=dict)
    counts_before: dict[str, int | None] = field(default_factory=dict)
    counts_after: dict[str, int | None] = field(default_factory=dict)
    shrunk: list[str] = field(default_factory=list)


#: Councils where a read of this run listed somebody new, or confirmed that somebody left.
CHANGED_SQL = """
SELECT count(DISTINCT jurisdiction_id) FROM gold.council_member_term
WHERE (first_seen_on >= %(day)s AND possible_from IS NOT NULL) OR gone_confirmed_on >= %(day)s
"""


def _changed(since: datetime) -> int:
    conn = nightly_guard._psycopg2_connect(nightly_guard.database_url() or "")()
    try:
        with conn.cursor() as cur:
            cur.execute(CHANGED_SQL, {"day": since.date()})
            return cur.fetchone()[0]
    finally:
        conn.close()


def read_runs(root: Path) -> list[dict]:
    return news_nightly.read_runs(root, RUNS_FILE)


def read_steps(max_minutes: float, summary_file: Path) -> tuple[tuple[str, float, tuple[str, ...]], ...]:
    """(name, minutes it may take, module and options) of each step before the build."""
    return (
        ("websites", max_minutes + READ_GRACE_MINUTES, (
            "scrapers.officials.read_pages", "--due", "--limit", "5000", "--concurrency", "32", "--max-minutes", f"{max_minutes:g}",
            "--summary-file", str(summary_file), "--apply")),
        ("archive", ARCHIVE_MINUTES + ARCHIVE_GRACE_MINUTES, (
            "scrapers.officials.archive_history", "--max-minutes", f"{ARCHIVE_MINUTES:g}", "--apply")),
    )


def build_args() -> list[str]:
    return ["build", "--select", *NIGHTLY_MODELS, "--indirect-selection", "buildable"]


def _summary(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run_officials_nightly(
    *,
    root: Path | None = None,
    max_minutes: float = MAX_MINUTES,
    max_shrink: float = nightly_guard.DEFAULT_MAX_SHRINK,
    dry_run: bool = False,
    run_step: Callable[[Path, Sequence[str], float], int] = _run_step,
    run_guarded: Callable[..., int] = _run_guarded,
    parse: Callable[[Path], int] = _parse,
    protected: Callable[[Path, Sequence[str]], list[str]] = _protected,
    count: Callable[[Path, Sequence[str]], Mapping[str, int | None]] = _count,
    changed: Callable[[datetime], int] = _changed,
    clear_cache: Callable[[], bool] = _clear_cache,
    alert: Callable[[str, str], None] = _alert,
    write_record: Callable[[Path, RunRecord], None] = _write_record,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """One night's run. Build lock still busy after the wait: skipped (exit 0, with an alert). A failure or stop: exit 1."""
    checkout = root or repo_root()
    project = checkout / "dbt_project"
    summary = checkout / READ_SUMMARY
    if not (project / "dbt_project.yml").is_file():
        logger.error("No dbt project at {}", project)
        return EXIT_FAIL
    steps = read_steps(max_minutes, summary)
    if dry_run:
        for _name, minutes, args in steps:
            logger.info("dry-run: python -m {} (at most {:.0f} minutes)", " ".join(args), minutes)
        logger.info("dry-run: dbt parse, refuse a protected model, count, dbt {}, count, clear the API cache", " ".join(build_args()))
        return EXIT_OK

    started, since = clock(), now()
    record = RunRecord(started_at=now().isoformat(timespec="seconds"))
    problems: list[tuple[str, int | None, str]] = []

    def finish(status: str, step: str | None = None, code: int | None = None) -> None:
        record.status, record.failed_step, record.exit_code = status, step, code
        record.minutes = round((clock() - started) / 60, 1)
        record.finished_at = now().isoformat(timespec="seconds")
        write_record(checkout, record)

    def tell(status: str, step: str, code: int | None) -> None:
        alert(
            f"officials-nightly {status}",
            f"Step {step} {status} at {now().astimezone().strftime('%H:%M')} after {record.minutes} minutes"
            + (f" (exit {code})." if code is not None else "."),
        )

    def fail(step: str, code: int | None, why: str) -> int:
        logger.error("Officials nightly failed at {}: {}", step, why)
        finish("failed", step, code)  # the record first: an alert problem must not lose it
        tell("failed", step, code)
        return EXIT_FAIL

    def fail_problems() -> int:
        return fail(" and ".join(p[0] for p in problems), problems[0][1], "; ".join(p[2] for p in problems))

    step = "websites"
    try:
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.unlink(missing_ok=True)  # never last night's numbers
        for step, minutes, args in steps:
            step_started = clock()
            try:
                code, why = run_step(checkout, args, minutes), None
            except Exception as exc:  # noqa: BLE001 - logged by type only; what landed is still built
                code, why = None, f"{step} did not start ({type(exc).__name__})"
            record.steps[step] = round((clock() - step_started) / 60, 1)
            if code == OUT_OF_TIME:
                record.out_of_time.append(step)  # every place is saved as it is read; the next night goes on
            elif code != 0:
                problems.append((step, code, why or f"{step} exited {code}"))
        read = _summary(summary)
        for name in READ_FIELDS if read else ():
            setattr(record, name, read.get(name))
        if read and read.get("places_read") and not read.get("councils_read"):
            problems.append(("websites", None, "no council could be read"))  # the network, or a broken rule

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
        try:
            record.counts_before = dict(count(project, NIGHTLY_MODELS))
        except Exception as exc:  # noqa: BLE001 - logged by type only
            return fail(step, None, f"row counts before failed ({type(exc).__name__})")

        step, step_started = "build", clock()
        code = run_guarded(build_args(), cwd=project, wait_minutes=WAIT_MINUTES)
        record.steps["build"] = round((clock() - step_started) / 60, 1)
        if code == dbt_guard.EXIT_BUSY:
            logger.warning("Officials nightly skipped the build: another dbt build held the lock. The next run publishes the read.")
            if problems:
                return fail_problems()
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

        try:
            record.councils_changed = changed(since)
        except Exception as exc:  # noqa: BLE001 - a missing number never fails the night
            logger.warning("Could not count the councils that changed ({})", type(exc).__name__)

        step = "cache"
        if not clear_cache():
            logger.warning("API cache version not moved (is the API local and running?)")
        if shrunk:
            return fail("counts", None, "; ".join(record.shrunk))
        if problems:
            return fail_problems()
    except Stopped as exc:
        return fail(step, None, f"stopped ({exc})")

    finish("ok")
    logger.success("Officials nightly done in {:.1f} minutes: {} places read, {} councils", record.minutes,
                   record.places_read or 0, record.councils_read or 0)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m hosting.officials_nightly",
                                     description="Read the council lists due tonight and keep their history (#6065).")
    parser.add_argument("--max-minutes", type=float, default=MAX_MINUTES,
                        help=f"minutes the read may start new places (default {MAX_MINUTES:.0f})")
    parser.add_argument("--max-shrink", type=float, default=nightly_guard.DEFAULT_MAX_SHRINK,
                        help="share of rows a table may lose before the run counts as failed (default 0.10)")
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
    return run_officials_nightly(root=opts.root, max_minutes=opts.max_minutes, max_shrink=opts.max_shrink, dry_run=opts.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
