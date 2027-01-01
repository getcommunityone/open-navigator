"""Tag the night's new transcripts with topics and append the finished week's edition (#4582).

New transcripts reach bronze every night, but nothing turned them into topics on a schedule: the topic scan last ran
by hand, and the week of 2026-12-07's editions went out with no topics. This command runs from
``topic-nightly.timer`` (``packages/hosting/systemd/``) each morning, on the local warehouse only:

1. ``dbt parse``, then refuse if any model in ``NIGHTLY_MODELS`` is tagged ``protected_after_drop`` (the owner released
   these on #4582, option 1; a model tagged again later must not be rebuilt here without a new decision).
2. Row counts of the listed tables (``hosting.nightly_guard``), before. No counts, no build: the run fails instead.
3. ``dbt build --selector nightly_meetings_topic_nightly``: the guarded meeting and transcript rebuild the owner chose on #4523, so the
   night's transcripts are in ``event_documents`` before they are tagged. Each of its models rolls its own rebuild
   back rather than lose rows.
4. ``dbt build --select <NIGHTLY_MODELS>`` with ``keyword_scan_batch``: the topic scan (newest transcripts first),
   its links, the meeting list the edition reads, the topic and recorded meeting counts (#5103), and the weekly
   edition. ``weekly_edition`` only appends a finished week, so the Monday run adds last week with its topics. The
   ``on-run-end`` hook republishes the ``public`` views (``publish_public_serving``, view mode, this database only).
5. Row counts after; a table that lost more than 10% of its rows is reported as a failure (the live week,
   ``weekly_edition_live_item``, is counted but not checked: it starts empty each Monday).
6. Moves the local API's data version (``hosting.warm_api``), so the site drops its cached answers.

A dbt step that fails because the database restarted under it waits for the database and runs once more (#5883). Any other
failure stops the run.

Every dbt step goes through ``hosting.dbt_guard``. The first waits 0 minutes: when another build holds the lock, the
night is skipped (exit 0). The topics step waits up to an hour, since the meetings half has run. It never names a dbt
target, so it can't publish to Neon or Lakebase. A failure, or a stop from systemd, writes the run's line and then sends
a job alert through ntfy (``core_lib.job_watch.send_ntfy``) with the step name and time only, never log text. Each run
appends one JSON line (steps, minutes, counts) to ``data/cache/topic_nightly/runs.jsonl``. ``main`` loads the repo's
``.env`` and ``~/.config/open-navigator/job-watch.env`` without overriding, so a hand run matches the timer.

    python -m hosting.topic_nightly
    python -m hosting.topic_nightly --dry-run
    python -m hosting.topic_nightly --batch 5000

Docs: ``web_docs/docs/development/start-all.md`` (Nightly timers) and ``nightly-rebuild-guard.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from hosting import dbt_guard, nightly_guard

#: The models rebuilt each night, by name and in build order (#4582). Never a ``+model`` walk. None may be tagged
#: ``protected_after_drop``; the incremental topic models were released from it on #4582 (owner, option 1)
#: and the two yearly counts on #5103 (owner).
NIGHTLY_MODELS: tuple[str, ...] = (
    "int_transcript_place_correction",  # the reviewed state of recordings filed under the wrong one (#5237)
    "int_transcript_keyword_topic",  # incremental: tags transcripts not yet in the scan log
    "int_transcript_keyword_scan",  # incremental: logs what was scanned, same run and same batch
    "topic_transcript_link",  # incremental: the served quote links
    "student_event_video",
    # Channel-discovered YouTube videos arrive in bronze_event_youtube with a blank jurisdiction_id, so resolve them
    # before int_recorded_meeting, meeting_video_jurisdiction, and Reels (#5735).
    "int_event_youtube__jurisdiction_resolved",
    "int_recorded_meeting",
    # Two YouTube videos of one meeting (#3272, #3010): the candidates, the pairs not scored yet, and the matches.
    "int_meeting_copy__youtube_group",
    "int_meeting_copy__youtube_pair",
    "int_youtube_transcript_fingerprint",  # incremental: at most youtube_fingerprint_batch transcripts a night
    "int_meeting_copy__youtube_overlap",
    "int_meeting_copy__youtube",
    "meeting_source_map",
    # The counts every map and share reads (#5103). They used to refresh only by hand, so the maps fell behind.
    "topic_meeting",
    "meeting_video_jurisdiction",  # the government each meeting is counted for on the question maps (#5155)
    # The topic clips of Reels (#5698). The lists of school boards, bodies and videos that aren't meetings come first: a
    # recording without a row in meeting_body_type makes no clip.
    "int_school_board_recording",
    "int_not_a_meeting_recording",
    "stg_jev__meeting_body",  # a view meeting_body_type reads; it was missing here once, and that stops everything after it
    "meeting_body_type",
    "meeting_official_document",  # the agenda and minutes each meeting page shows (#5714)
    "int_recording_last_caption",  # the decision clips follow the same lists: a clip that has to leave leaves the same night
    "int_decision_recording_line",  # the timed words of each recording with decisions, and where they say each item starts:
    "int_decision_spoken_start",  # a clip whose captions arrived today joins Reels tonight (#5989)
    "decision_clip",
    "decision_clip_topic",
    "int_topic_busiest_minute",  # incremental: reads recordings not yet read, newest first
    "stg_jev__reel_minute",  # a view int_reel_topic_clip reads (#5743): without it here the clips would stop
    "int_reel_topic_clip",
    "stg_youtube__video_gone",  # a view reel reads: the clips of removed videos leave (#5785)
    "stg_youtube__embed_blocked",  # and videos YouTube won't play here go to archive.org's copy, or leave (#6010)
    "reel",
    "reel_topic",
    "reel_area",
    "reel_still",  # the picture of a clip on a city's own portal (#6055); platform-nightly takes the frames
    "int_civic__decision_place",  # keep decision governments current with newly analysed decisions (#5337)
    "topic_meeting_year",
    "recorded_meeting_year",
    "recorded_meeting_county",
    "topic_outcome_count",
    "int_weekly_edition__meeting",
    "int_weekly_edition__meeting_copy",
    "int_weekly_edition__member",
    "int_weekly_edition__source",
    "int_weekly_edition__spine",
    "weekly_edition",  # incremental append: adds a finished week, never rewrites one
    "weekly_edition_item",  # incremental append: that week's lines
    "weekly_edition_live_item",  # this week so far, on the town page (#4600)
    "str_alliance",  # counts short-term rental links; its test fails when only the links are rebuilt
)

#: Tests left out of the topics step (#5103). dbt picks them up because they read the counts above, but each compares
#: them with a table this job doesn't rebuild, so ordinary drift would fail the morning: the trending terms (rebuilt by
#: hand one state at a time, trending-terms-and-hot-words.md) and two models still tagged protected_after_drop. The school
#: board test reads the trending terms' quotes and the data center tables too: a recording newly known as a school board's stays
#: in them until they are rebuilt (#5698). The clips of Reels have their own check. They still run whenever those tables are
#: rebuilt.
TOPICS_EXCLUDED_TESTS: tuple[str, ...] = (
    "assert_trending_meeting_base_matches_recorded_year",
    "assert_topic_meeting_lean_within_topic_meeting_year",
    "assert_school_board_recording_held_out_of_data_center",
)

#: The guarded meeting and transcript rebuild (#4523), without the three topic tests dbt's eager test selection pulls in
#: (dbt_project/selectors.yml). Those check the scan against the transcripts, so the topics step runs them; in the
#: meetings step the night's new transcripts aren't scanned yet and the scan-coverage test would fail every morning.
MEETINGS_SELECTOR = "nightly_meetings_topic_nightly"

#: Topic definitions are not rebuilt here. int_topic_phrase and int_topic_keyword_hash change only when someone edits a
#: topic, and an edit removes that topic's links on every transcript while a batched run scans only part of them, so
#: the links would be missing for weeks. A topic edit is applied by hand (nightly-rebuild-guard.md).
TOPIC_DEFINITION_MODELS: tuple[str, ...] = (
    "int_topic_phrase",
    "int_topic_keyword_hash",
)

#: Seconds a stopped run gives dbt to cancel its queries (SIGINT) before it is killed.
STOP_GRACE_SECONDS = 60

#: Unscanned transcripts tagged per night, newest first (macros/keyword_scan_batch.sql). PR #4627 timed 20,000 at
#: 102 minutes under load, so 10,000 is about 50 minutes and keeps the whole run well inside the unit's 4 hours.
DEFAULT_BATCH = 10000

#: Minutes the topics step waits for the lock. The meetings step skips the night when busy; once it has run, the
#: topics must follow, so a build that slips into the gap between the two steps is waited for, not a reason to skip.
TOPICS_WAIT_MINUTES = 60.0

#: Seconds a step that lost the database waits for it to answer before the run fails (#5883), and how often it asks.
DATABASE_WAIT_SECONDS = 600.0
DATABASE_POLL_SECONDS = 15.0

#: Tables rebuilt for a rolling window, left out of the shrink check (still counted): the live week empties each Monday.
NO_SHRINK_CHECK = frozenset({"gold.weekly_edition_live_item"})

#: Schemas whose tables are counted before and after (the scan tables are in ``intermediate``).
COUNTED_SCHEMAS: tuple[str, ...] = ("gold", "intermediate")

EXIT_OK = 0
EXIT_FAIL = 1

RUNS_FILE = Path("data") / "cache" / "topic_nightly" / "runs.jsonl"

#: Where ``dbt parse`` writes this run's manifest, so it never overwrites ``target/`` under a build that is running.
PARSE_TARGET = Path("target") / "topic_nightly"


@dataclass
class RunRecord:
    started_at: str
    status: str = "running"  # ok | skipped | failed
    failed_step: str | None = None
    exit_code: int | None = None
    minutes: float | None = None
    batch: int = DEFAULT_BATCH
    steps: dict[str, float] = field(default_factory=dict)  # step name → minutes
    retried: list[str] = field(default_factory=list)  # steps run again after the database restarted (#5883)
    counts_before: dict[str, int | None] = field(default_factory=dict)
    counts_after: dict[str, int | None] = field(default_factory=dict)
    shrunk: list[str] = field(default_factory=list)


def repo_root(start: Path | None = None) -> Path:
    """Checkout root that holds ``dbt_project/`` (worktree or main)."""
    here = (start or Path.cwd()).resolve()
    for root in (here, *here.parents):
        if (root / "dbt_project" / "dbt_project.yml").is_file():
            return root
    raise FileNotFoundError("dbt_project/dbt_project.yml not found above " + str(here))


def build_steps(batch: int) -> list[tuple[str, list[str]]]:
    """The dbt calls, in order: (step name, dbt args)."""
    return [
        ("meetings", ["build", "--selector", MEETINGS_SELECTOR]),
        (
            "topics",
            [
                "build",
                "--select",
                *NIGHTLY_MODELS,
                "--exclude",
                *TOPICS_EXCLUDED_TESTS,
                "--vars",
                json.dumps({"keyword_scan_batch": int(batch)}),
            ],
        ),
    ]


def _run_guarded(
    dbt_args: Sequence[str], *, cwd: Path, wait_minutes: float = 0.0
) -> int:
    """``python -m hosting.dbt_guard --wait-minutes N -- …``; returns its exit code (dbt's own, or 75 when busy)."""
    cmd = [
        sys.executable,
        "-m",
        "hosting.dbt_guard",
        "--wait-minutes",
        str(wait_minutes),
        "--",
        *dbt_args,
    ]
    env = dict(os.environ)
    env.setdefault("DBT_PROFILES_DIR", str(cwd))
    return run_stoppable(cmd, cwd=cwd, env=env)


def run_stoppable(cmd: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float | None = None) -> int:
    """Run a child and return its exit code; a stop asks it to end (SIGINT) before it is killed.

    So does ``timeout`` (seconds), which then raises ``subprocess.TimeoutExpired``.
    """
    logger.info("{}", " ".join(cmd))
    proc = subprocess.Popen(list(cmd), cwd=str(cwd), env=dict(env))
    try:
        return proc.wait(timeout=timeout)
    except (Stopped, subprocess.TimeoutExpired):
        # dbt cancels its own queries on SIGINT; a plain kill would leave them running with their locks.
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=STOP_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        raise


def _parse(project: Path) -> int:
    """``dbt parse`` (no lock) into its own target path, so the manifest carries today's tags."""
    return _run_guarded(["parse", "--target-path", str(PARSE_TARGET)], cwd=project)


def _manifest(project: Path) -> dict:
    return nightly_guard.load_manifest(project / PARSE_TARGET / "manifest.json")


def _count(project: Path, names: Sequence[str]) -> dict[str, int | None]:
    """Exact row counts of the named tables on the local warehouse; raises when it can't count."""
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    manifest = _manifest(project)
    tables = nightly_guard.counted_tables_for_names(manifest, names, COUNTED_SCHEMAS)
    return nightly_guard.count_rows(tables, nightly_guard._psycopg2_connect(url))


def _database_started() -> str | None:
    """When the local database last started, or None when it doesn't answer (or we have no address for it)."""
    url = nightly_guard.database_url()
    if not url:
        return None
    try:
        conn = nightly_guard._psycopg2_connect(url)()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_postmaster_start_time()::text")
                return cur.fetchone()[0]
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 — down, or still starting
        logger.info("The database doesn't answer ({})", type(exc).__name__)
        return None


def _protected(project: Path, names: Sequence[str]) -> list[str]:
    manifest = _manifest(project)
    return nightly_guard.protected_in_selection(
        names, nightly_guard.protected_models(manifest)
    )


def _clear_cache() -> bool:
    from hosting import warm_api

    return warm_api.move_cache_version(
        os.getenv("TOPIC_NIGHTLY_API_URL", "http://localhost:8001"), None
    )


def _alert(title: str, text: str) -> None:
    """One ntfy job alert: step names and times only, never log text. A failed send is logged, not raised."""
    try:
        from core_lib.job_watch import send_ntfy

        if not send_ntfy(title, text, urgent=True):
            logger.info("No JOB_WATCH_NTFY_TOPIC set: alert not sent")
    except Exception as exc:  # noqa: BLE001 — an alert problem never hides the run's own result
        logger.warning("Job alert not sent ({})", type(exc).__name__)


class Stopped(BaseException):
    """systemd (or a person) stopped the run: SIGTERM, raised where the run is so the record and alert still go out."""


def _on_sigterm(signum, frame):
    raise Stopped(f"signal {signum}")


def load_env(root: Path) -> None:
    """The repo ``.env`` and the job-alert file, never overriding what is set: ``make topic-nightly`` gets the same
    database URL and alert topic as the systemd unit."""
    from dotenv import load_dotenv

    for path in (
        root / ".env",
        Path.home() / ".config" / "open-navigator" / "job-watch.env",
    ):
        if path.is_file():
            load_dotenv(path, override=False)


def _write_record(root: Path, record: RunRecord) -> None:
    path = root / RUNS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def run_topic_nightly(
    *,
    root: Path | None = None,
    batch: int = DEFAULT_BATCH,
    max_shrink: float = nightly_guard.DEFAULT_MAX_SHRINK,
    dry_run: bool = False,
    run_guarded: Callable[..., int] = _run_guarded,
    parse: Callable[[Path], int] = _parse,
    protected: Callable[[Path, Sequence[str]], list[str]] = _protected,
    count: Callable[[Path, Sequence[str]], Mapping[str, int | None]] = _count,
    clear_cache: Callable[[], bool] = _clear_cache,
    alert: Callable[[str, str], None] = _alert,
    write_record: Callable[[Path, RunRecord], None] = _write_record,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    database_started: Callable[[], str | None] = _database_started,
) -> int:
    """One night's run. Lock busy at the start → exit 0 (skipped). Any failure or stop → record, alert, exit 1."""
    checkout = root or repo_root()
    project = checkout / "dbt_project"
    if not (project / "dbt_project.yml").is_file():
        logger.error("No dbt project at {}", project)
        return EXIT_FAIL
    if batch < 1:
        logger.error("--batch must be at least 1 (got {})", batch)
        return EXIT_FAIL

    steps = build_steps(batch)
    if dry_run:
        logger.info(
            "dry-run: dbt parse; refuse if any listed model is protected_after_drop"
        )
        for name, args in steps:
            logger.info("dry-run: {}: dbt {}", name, " ".join(args))
        logger.info(
            "dry-run: counts before/after (max shrink {:.0%}), then clear the API cache",
            max_shrink,
        )
        return EXIT_OK

    started = clock()
    record = RunRecord(started_at=now().isoformat(timespec="seconds"), batch=batch)

    def finish(status: str, step: str | None = None, code: int | None = None) -> None:
        record.status, record.failed_step, record.exit_code = status, step, code
        record.minutes = round((clock() - started) / 60, 1)
        write_record(checkout, record)

    def fail(step: str, code: int | None, why: str) -> int:
        logger.error("Topic nightly failed at {}: {}", step, why)
        finish(
            "failed", step, code
        )  # the record first: an alert problem must not lose it
        alert(
            "topic-nightly failed",
            f"Step {step} failed at {now().astimezone().strftime('%H:%M')} after {record.minutes} minutes"
            + (f" (exit {code})." if code is not None else "."),
        )
        return EXIT_FAIL

    def back_after_restart(before: str | None) -> bool:
        """Whether the database went away since ``before`` and answers again, waiting for it if need be (#5883)."""
        if before is None or (after := database_started()) == before:
            return False
        deadline = clock() + DATABASE_WAIT_SECONDS
        while after is None and clock() < deadline:
            sleep(DATABASE_POLL_SECONDS)
            after = database_started()
        return after is not None

    step = "parse"
    try:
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

        for step, args in build_steps(batch):
            step_started = clock()
            wait = 0.0 if step == "meetings" else TOPICS_WAIT_MINUTES
            before = database_started()
            code = run_guarded(args, cwd=project, wait_minutes=wait)
            busy = code == dbt_guard.EXIT_BUSY  # nothing ran
            if code != 0 and not busy and back_after_restart(before):
                logger.warning("The database restarted during {}; running it once more", step)
                record.retried.append(step)
                code = run_guarded(args, cwd=project, wait_minutes=TOPICS_WAIT_MINUTES)
            record.steps[step] = round((clock() - step_started) / 60, 1)
            if busy and step == "meetings":
                logger.warning(
                    "Topic nightly skipped: another dbt build holds the lock (exit {}). Tomorrow's run catches up.",
                    dbt_guard.EXIT_BUSY,
                )
                finish("skipped", step)
                return EXIT_OK
            if code != 0:
                return fail(step, code, f"dbt {args[0]} exit {code}")

        step = "counts"
        try:
            record.counts_after = dict(count(project, NIGHTLY_MODELS))
        except Exception as exc:  # noqa: BLE001
            clear_cache()
            return fail(step, None, f"row counts after failed ({type(exc).__name__})")
        checked_before = {
            t: n for t, n in record.counts_before.items() if t not in NO_SHRINK_CHECK
        }
        shrunk = nightly_guard.shrunk_tables(
            checked_before, record.counts_after, max_shrink
        )
        record.shrunk = [s.describe() for s in shrunk]
        for line in record.shrunk:
            logger.error("Shrank: {}", line)

        step = "cache"
        if not clear_cache():
            logger.warning(
                "API cache version not moved (is the API local and running?)"
            )

        if shrunk:
            return fail(
                "counts",
                None,
                f"{len(shrunk)} table(s) shrank more than {max_shrink:.0%}",
            )
    except Stopped as exc:
        return fail(step, None, f"stopped ({exc})")

    for table in sorted(record.counts_after):
        before, after = record.counts_before.get(table), record.counts_after[table]
        logger.info(
            "{}: {} → {}",
            table,
            before if before is not None else "—",
            after if after is not None else "—",
        )
    finish("ok")
    logger.success(
        "Topic nightly done in {:.1f} minutes (batch {:,})", record.minutes, batch
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hosting.topic_nightly",
        description="Tag new transcripts with topics and append the finished week's edition (#4582).",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=DEFAULT_BATCH,
        help=f"unscanned transcripts to tag this run, newest first (default {DEFAULT_BATCH:,})",
    )
    parser.add_argument(
        "--max-shrink",
        type=float,
        default=nightly_guard.DEFAULT_MAX_SHRINK,
        help="share of rows a table may lose before the run counts as failed (default 0.10)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        help="checkout that holds dbt_project/ (default: found from here)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the steps; run nothing"
    )
    opts = parser.parse_args(argv)
    if not opts.dry_run:
        try:
            load_env(opts.root or repo_root())
        except FileNotFoundError as exc:
            logger.error("Not a checkout: {}", exc)
            return EXIT_FAIL
        signal.signal(signal.SIGTERM, _on_sigterm)
        signal.signal(signal.SIGINT, _on_sigterm)
    return run_topic_nightly(
        root=opts.root,
        batch=opts.batch,
        max_shrink=opts.max_shrink,
        dry_run=opts.dry_run,
    )


if __name__ == "__main__":
    raise SystemExit(main())
