"""Read local news every night and put it on the town pages (#5673).

A town's news stopped on December 18 because nothing read news on a schedule. This command runs from
``news-nightly.timer`` (``packages/hosting/systemd/``) each morning, on the local warehouse only:

1. **The papers' own feeds** (``ingestion.news.outlet_feeds``): headlines, links and dates into
   ``bronze.bronze_news_item`` (``source = 'outlet_rss'``).
2. **The Internet Archive**: GitHub reads the matched sites' saved homepages each night
   (``.github/workflows/ia-local-news-wayback.yml``, because this machine can't reach web.archive.org). This step
   downloads the newest finished scheduled run with ``gh run download`` into ``data/cache/ia_local_news/nightly/`` and
   lands it. No ``gh``, no run or no artifact is logged and noted on the run's line; it never stops the night.
3. ``dbt parse``, refuse if any model in ``NIGHTLY_MODELS`` is tagged ``protected_after_drop``, count their rows,
   ``dbt build --select <NIGHTLY_MODELS>`` through ``hosting.dbt_guard`` (which republishes the ``public`` views), and
   count again. A table that lost more than 10% of its rows is reported as a failure.
4. Moves the local API's data version (``hosting.warm_api``), so the site drops its cached answers.

No step asks a model anything: a headline Jev has not answered is judged by a free word rule
(``macros/local_government_headline.sql``). The dbt step waits up to an hour for another build, then skips the night.
It never names a dbt target, so it can't publish to Neon or Lakebase. A failure, or a stop from systemd, writes the
run's line and then sends a job alert through ntfy with the step name and time only, never log text. Each run appends
one JSON line to ``data/cache/news_nightly/runs.jsonl``, which the daily brief reads.

    python -m hosting.news_nightly
    python -m hosting.news_nightly --dry-run

Docs: ``web_docs/docs/data-sources/local-news-nightly.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ingestion.internet_archive import local_news
from ingestion.news import outlet_feeds, store
from loguru import logger

from hosting import dbt_guard, nightly_guard
from hosting.topic_nightly import (
    Stopped,
    _alert,
    _clear_cache,
    _on_sigterm,
    _run_guarded,
    load_env,
    repo_root,
)

#: The models rebuilt each night, by name. Never a ``+model`` walk. ``news_item`` is one row per link, so it has to
#: take the night's headlines before a town page can; ``news_story`` is rebuilt with it because a rebuild of
#: ``news_item`` drops its foreign key.
NIGHTLY_MODELS: tuple[str, ...] = (
    "int_ia_local_news_site__place",
    "stg_news_item__place_pick",  # stories a person added to one town (#5796)
    "news_item",
    "news_item_jurisdiction",
    "news_story",
    "place_local_news",
    "place_local_news_check",  # when each place's sites were last read
)

#: Schemas whose tables are counted before and after.
COUNTED_SCHEMAS: tuple[str, ...] = ("gold", "intermediate")

#: Minutes the build waits for another dbt build before the night is skipped. The build itself takes a few minutes.
WAIT_MINUTES = 60.0

EXIT_OK = 0
EXIT_FAIL = 1

RUNS_FILE = Path("data") / "cache" / "news_nightly" / "runs.jsonl"
ARCHIVE_DIR = Path("data") / "cache" / "ia_local_news" / "nightly"
FEED_SEED = Path("dbt_project") / "seeds" / "local_news_feeds.csv"

#: Where ``dbt parse`` writes this run's manifest, so it never overwrites ``target/`` under a build that is running.
PARSE_TARGET = Path("target") / "news_nightly"

GH_REPO = "getcommunityone/open-navigator"
ARCHIVE_WORKFLOW = "ia-local-news-wayback.yml"
#: A newest scheduled read older than this is noted on the run's line: a night at GitHub was missed.
ARCHIVE_STALE = timedelta(hours=48)
GH_TIMEOUT_SECONDS = 300


@dataclass
class ArchiveRead:
    """What the Internet Archive step did. ``loaded`` is the workflow run whose files are in bronze."""

    loaded: int | None = None
    new: int | None = None
    problem: str | None = None


@dataclass
class RunRecord:
    started_at: str
    finished_at: str | None = None
    status: str = "running"  # ok | skipped | failed
    failed_step: str | None = None
    exit_code: int | None = None
    minutes: float | None = None
    feeds: int | None = None
    feeds_read: int | None = None
    headlines: int | None = None
    new_from_feeds: int | None = None
    archive_run_id: int | None = None
    new_from_archive: int | None = None
    archive_problem: str | None = None
    steps: dict[str, float] = field(default_factory=dict)  # step name → minutes
    counts_before: dict[str, int | None] = field(default_factory=dict)
    counts_after: dict[str, int | None] = field(default_factory=dict)
    shrunk: list[str] = field(default_factory=list)


def read_runs(root: Path, runs_file: Path = RUNS_FILE) -> list[dict]:
    """The run lines, oldest first; a damaged line is skipped."""
    path = root / runs_file
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            out.append(record)
    return out


def _last_archive_run(records: Sequence[Mapping]) -> int | None:
    return next((r["archive_run_id"] for r in reversed(records) if r.get("archive_run_id")), None)


def _read_feeds(root: Path) -> outlet_feeds.RunSummary:
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    return outlet_feeds.run(feeds=outlet_feeds.read_feeds(root / FEED_SEED), dsn=url)


def gh_bin() -> str | None:
    """``gh`` on PATH, else ``~/.local/bin/gh``: a systemd user service's PATH doesn't have the latter."""
    found = shutil.which("gh")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / "gh"
    return str(local) if local.is_file() else None


def _gh(args: Sequence[str]) -> subprocess.CompletedProcess:
    """``gh`` with its own login: the ``.env`` GITHUB_TOKEN this job loads would replace it."""
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    env["GH_PROMPT_DISABLED"] = "1"
    return subprocess.run(
        list(args), env=env, capture_output=True, text=True, timeout=GH_TIMEOUT_SECONDS, check=False
    )


def _load_archive(folder: Path) -> int:
    """Land the run's files; returns how many Internet Archive headlines bronze did not hold before."""
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    conn = store.connect(url)
    try:
        store.create_tables(conn)

        def held() -> int:
            with conn.cursor() as cur:
                cur.execute(f"SELECT count(*) FROM {store.ITEM_TABLE} WHERE source = %s", (local_news.SOURCE,))
                return int(cur.fetchone()[0])

        before = held()
        local_news.load_dir(conn, folder)
        return held() - before
    finally:
        conn.close()


def read_archive(
    root: Path,
    loaded_before: int | None,
    *,
    gh: str | None,
    run_gh: Callable[[Sequence[str]], subprocess.CompletedProcess] = _gh,
    load: Callable[[Path], int] = _load_archive,
    now: datetime,
) -> ArchiveRead:
    """Download the newest finished scheduled run and land it. Never raises: the reason is in ``problem``."""
    out = ArchiveRead()
    if not gh:
        out.problem = "gh is not installed"
        return out
    step = "list the runs"
    try:
        listed = run_gh(
            [gh, "run", "list", "--repo", GH_REPO, "--workflow", ARCHIVE_WORKFLOW, "--event", "schedule",
             "--status", "completed", "--limit", "10", "--json", "databaseId,conclusion,createdAt"]
        )
        if listed.returncode != 0:
            out.problem = f"gh could not list the runs (exit {listed.returncode})"
            return out
        # A run cancelled while it waited its turn (behind a by-hand full read) never read anything.
        runs = [r for r in json.loads(listed.stdout or "[]") if r.get("conclusion") not in ("cancelled", "skipped")]
        if not runs:
            out.problem = "no finished scheduled run yet"
            return out
        run_id = int(runs[0]["databaseId"])
        notes = []
        if runs[0].get("conclusion") != "success":
            notes.append(f"run {run_id} ended as {runs[0].get('conclusion')}")
        created = datetime.fromisoformat(str(runs[0]["createdAt"]))
        if now - created > ARCHIVE_STALE:
            notes.append(f"the newest scheduled read is from {created:%Y-%m-%d}")
        if run_id == loaded_before:
            out.loaded, out.new = run_id, 0
        else:
            step = "download the run"
            folder = root / ARCHIVE_DIR / str(run_id)
            if not folder.is_dir():
                folder.parent.mkdir(parents=True, exist_ok=True)
                part = Path(tempfile.mkdtemp(prefix=f"{run_id}-part-", dir=folder.parent))
                got = run_gh([gh, "run", "download", str(run_id), "--repo", GH_REPO, "--dir", str(part)])
                if got.returncode != 0:
                    notes.append(f"run {run_id} has no result to download (exit {got.returncode})")
                    out.problem = "; ".join(notes)
                    return out
                part.rename(folder)
            step = "load the run"
            out.new = load(folder)
            out.loaded = run_id
        out.problem = "; ".join(notes) or None
    except Exception as exc:  # noqa: BLE001 — logged by type only; the feeds' news still goes out
        out.problem = f"could not {step} ({type(exc).__name__})"
    return out


def _archive(root: Path, loaded_before: int | None) -> ArchiveRead:
    return read_archive(root, loaded_before, gh=gh_bin(), now=datetime.now(UTC))


# ``parse_target`` lets another nightly job (hosting.platform_nightly) use these with its own manifest folder.
def _parse(project: Path, parse_target: Path = PARSE_TARGET) -> int:
    return _run_guarded(["parse", "--target-path", str(parse_target)], cwd=project)


def _manifest(project: Path, parse_target: Path = PARSE_TARGET) -> dict:
    return nightly_guard.load_manifest(project / parse_target / "manifest.json")


def _protected(project: Path, names: Sequence[str], parse_target: Path = PARSE_TARGET) -> list[str]:
    protected = nightly_guard.protected_models(_manifest(project, parse_target))
    return nightly_guard.protected_in_selection(names, protected)


def _count(project: Path, names: Sequence[str], parse_target: Path = PARSE_TARGET) -> dict[str, int | None]:
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    tables = nightly_guard.counted_tables_for_names(_manifest(project, parse_target), names, COUNTED_SCHEMAS)
    return nightly_guard.count_rows(tables, nightly_guard._psycopg2_connect(url))


def build_args() -> list[str]:
    return ["build", "--select", *NIGHTLY_MODELS, "--indirect-selection", "buildable"]


def _write_record(root: Path, record: RunRecord, runs_file: Path = RUNS_FILE) -> None:
    path = root / runs_file
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def run_news_nightly(
    *,
    root: Path | None = None,
    max_shrink: float = nightly_guard.DEFAULT_MAX_SHRINK,
    dry_run: bool = False,
    read_feeds: Callable[[Path], outlet_feeds.RunSummary] = _read_feeds,
    archive: Callable[[Path, int | None], ArchiveRead] = _archive,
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
    """One night's run. Build lock still busy after the wait → skipped (exit 0). A failure or stop → alert, exit 1.

    Feeds that all fail don't stop the night: what the Internet Archive brought is still built, then the run is
    reported as failed.
    """
    checkout = root or repo_root()
    project = checkout / "dbt_project"
    if not (project / "dbt_project.yml").is_file():
        logger.error("No dbt project at {}", project)
        return EXIT_FAIL
    if dry_run:
        logger.info("dry-run: read the feeds in {} (python -m ingestion.news.outlet_feeds)", FEED_SEED)
        logger.info("dry-run: download and load the newest finished scheduled run of {}", ARCHIVE_WORKFLOW)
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

    def fail(step: str, code: int | None, why: str) -> int:
        logger.error("News nightly failed at {}: {}", step, why)
        finish("failed", step, code)  # the record first: an alert problem must not lose it
        alert(
            "news-nightly failed",
            f"Step {step} failed at {now().astimezone().strftime('%H:%M')} after {record.minutes} minutes"
            + (f" (exit {code})." if code is not None else "."),
        )
        return EXIT_FAIL

    step = "feeds"
    feeds_ok = False
    try:
        step_started = clock()
        try:
            summary = read_feeds(checkout)
            record.feeds, record.feeds_read = summary.feeds, summary.feeds_read
            record.headlines, record.new_from_feeds = summary.stories, summary.new
            feeds_ok = summary.feeds_read > 0
        except Exception as exc:  # noqa: BLE001 — logged by type only; the night goes on
            logger.error("The feeds were not read ({})", type(exc).__name__)
        record.steps["feeds"] = round((clock() - step_started) / 60, 1)

        step, step_started = "archive", clock()
        read = archive(checkout, _last_archive_run(read_runs(checkout)))
        record.archive_run_id, record.new_from_archive = read.loaded, read.new
        record.archive_problem = read.problem
        if read.problem:
            logger.warning("Internet Archive: {}", read.problem)
        record.steps["archive"] = round((clock() - step_started) / 60, 1)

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
            logger.warning("News nightly skipped the build: another dbt build held the lock for {:.0f} minutes. "
                           "The headlines are in bronze; tomorrow's run publishes them.", WAIT_MINUTES)
            finish("skipped", step)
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
        if not feeds_ok:
            return fail("feeds", None, "no feed was read")
    except Stopped as exc:
        return fail(step, None, f"stopped ({exc})")

    finish("ok")
    logger.success(
        "News nightly done in {:.1f} minutes: {} new headlines from the feeds, {} from the Internet Archive",
        record.minutes, record.new_from_feeds or 0, record.new_from_archive or 0,
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hosting.news_nightly",
        description="Read local news from the papers' feeds and the Internet Archive, then rebuild the pages (#5673).",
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
    return run_news_nightly(root=opts.root, max_shrink=opts.max_shrink, dry_run=opts.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
