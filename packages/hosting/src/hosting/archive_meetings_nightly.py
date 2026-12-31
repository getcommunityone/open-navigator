"""Bring in the night's new town meetings from archive.org, with their transcripts (#5699).

Local TV stations and governments put their public meetings on archive.org, most of them with captions. This command
runs from ``archive-meetings-nightly.timer`` (``packages/hosting/systemd/``) at 2:00 a.m. Central, on the local warehouse only:

1. **items**: what was put in the Community Media collection since the last good run, less two days
   (``ingestion.internet_archive.catalog``), into ``bronze.bronze_internet_archive_item``.
2. **places**: ``dbt build`` of ``PLACE_MODELS`` through ``hosting.dbt_guard``, so each new meeting gets its town. When another build
   holds the lock past the wait, the night goes on with the towns it has.
3. **captions**: the caption files we don't hold, best first (``captions.TARGETS_SQL``), at most ``--max-captions``: one
   request at a time, at least 0.75 seconds apart. A 403, a second 429 or too little disk stops it. While another run is
   fetching, it asks for nothing.
4. **load**: what was fetched, with its times, into ``bronze.bronze_internet_archive_transcript``.
5. **list**: ``dbt build`` of ``LIST_MODELS``, the meetings the site lists, each with its town, its day and whether we hold
   its words (#5700). ``hosting.topic_nightly`` then takes those words in, later the same morning.

No step asks a model anything. A failure, or a stop from systemd, writes the run's line and then sends a job alert
through ntfy with the step name and time only, never log text. Each run appends one JSON line to
``data/cache/archive_meetings_nightly/runs.jsonl``.

    python -m hosting.archive_meetings_nightly
    python -m hosting.archive_meetings_nightly --max-captions 500
    python -m hosting.archive_meetings_nightly --dry-run

Docs: ``web_docs/docs/development/internet-archive-community-media.md``.
"""

from __future__ import annotations

import argparse
import json
import signal
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from ingestion.internet_archive import captions, catalog
from loguru import logger

from hosting import dbt_guard, nightly_guard
from hosting.topic_nightly import (
    Stopped,
    _alert,
    _on_sigterm,
    _run_guarded,
    load_env,
    repo_root,
)

#: The models that give an item its town, in build order. Never a ``+model`` walk.
PLACE_MODELS: tuple[str, ...] = (
    "int_internet_archive_meeting",
    "int_internet_archive__meeting_title",
    "int_internet_archive__meeting_place",
)

#: The meetings the site lists (#5700), once the night's words are in.
LIST_MODELS: tuple[str, ...] = ("meeting_internet_archive",)

COLLECTION = "community_media"
#: Meetings before this day are not listed yet; the older ones are a run of their own.
MEETINGS_SINCE = "2025-01-01"
#: Days read again before the last good run: archive.org can list an item a day after its upload.
OVERLAP = timedelta(days=2)
#: How far back the first run looks.
FIRST_LOOK_BACK = timedelta(days=14)

#: About two hours at three seconds a meeting; a night brings a few hundred.
MAX_CAPTIONS = 2000
WAIT_MINUTES = 30.0

EXIT_OK = 0
EXIT_FAIL = 1

RUNS_FILE = Path("data") / "cache" / "archive_meetings_nightly" / "runs.jsonl"
CAPTIONS_DIR = Path("data") / "cache" / "ia_captions"


@dataclass
class RunRecord:
    started_at: str
    finished_at: str | None = None
    status: str = "running"  # ok | failed
    failed_step: str | None = None
    minutes: float | None = None
    added_since: str | None = None
    places_built: bool | None = None
    list_built: bool | None = None
    captions_asked: int | None = None
    captions_with_text: int | None = None
    captions_stopped: str | None = None
    loaded: int | None = None
    steps: dict[str, float] = field(default_factory=dict)  # step name → minutes


def read_runs(root: Path) -> list[dict]:
    """The run lines, oldest first; a damaged line is skipped."""
    path = root / RUNS_FILE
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


def added_since(records: Sequence[dict], now: datetime) -> date:
    """The day to list new items from: the last run whose items were read, less ``OVERLAP``."""
    for record in reversed(records):
        if "items" in (record.get("steps") or {}):
            return (datetime.fromisoformat(record["started_at"]) - OVERLAP).date()
    return (now - FIRST_LOOK_BACK).date()


def _items(root: Path, since: date) -> int:
    url = nightly_guard.database_url()
    if not url:
        raise LookupError("no LOCAL_DATABASE_URL or OPEN_NAVIGATOR_DATABASE_URL")
    args = catalog.build_parser().parse_args(
        [
            "--collection",
            COLLECTION,
            "--since",
            MEETINGS_SINCE,
            "--added-since",
            since.isoformat(),
            "--limit",
            "0",
            "--fresh",
            "--apply",
            "--dsn",
            url,
            "--resume-file",
            str(root / RUNS_FILE.parent / "items_resume.json"),
        ]
    )
    return catalog.run(args)


def _build(project: Path, models: Sequence[str]) -> int:
    return _run_guarded(build_args(models), cwd=project, wait_minutes=WAIT_MINUTES)


def build_args(models: Sequence[str] = PLACE_MODELS) -> list[str]:
    return ["build", "--select", *models, "--indirect-selection", "buildable"]


def _captions(root: Path, limit: int) -> captions.FetchSummary:
    return captions.fetch_many(captions.query_targets([], limit), root / CAPTIONS_DIR)


def _load(root: Path) -> int:
    return captions.load_folder(root / CAPTIONS_DIR)


def _write_record(root: Path, record: RunRecord) -> None:
    path = root / RUNS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def run_archive_meetings_nightly(
    *,
    root: Path | None = None,
    max_captions: int = MAX_CAPTIONS,
    dry_run: bool = False,
    items: Callable[[Path, date], int] = _items,
    build: Callable[[Path, Sequence[str]], int] = _build,
    fetch: Callable[[Path, int], captions.FetchSummary] = _captions,
    load: Callable[[Path], int] = _load,
    alert: Callable[[str, str], None] = _alert,
    write_record: Callable[[Path, RunRecord], None] = _write_record,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """One night's run. What was fetched is loaded even when a step before it failed; then the run is reported as failed."""
    checkout = root or repo_root()
    since = added_since(read_runs(checkout), now())
    if dry_run:
        logger.info("dry-run: list the items added to {} since {}", COLLECTION, since)
        logger.info("dry-run: dbt {}", " ".join(build_args()))
        logger.info(
            "dry-run: fetch at most {:,} caption files into {}, then load them",
            max_captions,
            CAPTIONS_DIR,
        )
        logger.info("dry-run: dbt {}", " ".join(build_args(LIST_MODELS)))
        return EXIT_OK

    started = clock()
    record = RunRecord(
        started_at=now().isoformat(timespec="seconds"), added_since=since.isoformat()
    )
    failed: str | None = None

    def finish() -> int:
        record.status, record.failed_step = (
            ("failed", failed) if failed else ("ok", None)
        )
        record.minutes = round((clock() - started) / 60, 1)
        record.finished_at = now().isoformat(timespec="seconds")
        write_record(
            checkout, record
        )  # the record first: an alert problem must not lose it
        if failed:
            alert(
                "archive-meetings-nightly failed",
                f"Step {failed} failed at {now().astimezone().strftime('%H:%M')} after {record.minutes} minutes.",
            )
            return EXIT_FAIL
        logger.success(
            "archive.org night done in {} minutes: {} captions asked for, {} loaded",
            record.minutes,
            record.captions_asked or 0,
            record.loaded or 0,
        )
        return EXIT_OK

    step = "items"
    try:
        for step in ("items", "places", "captions", "load", "list"):
            step_started = clock()
            try:
                if step == "items":
                    code = items(checkout, since)
                    if code != 0:
                        raise RuntimeError(f"exit {code}")
                elif step in ("places", "list"):
                    code = build(
                        checkout / "dbt_project",
                        PLACE_MODELS if step == "places" else LIST_MODELS,
                    )
                    if step == "places":
                        record.places_built = code == 0
                    else:
                        record.list_built = code == 0
                    if code == dbt_guard.EXIT_BUSY:
                        logger.warning(
                            "Another dbt build held the lock for {:.0f} minutes; the {} last night's",
                            WAIT_MINUTES,
                            "towns are" if step == "places" else "list is",
                        )
                    elif code != 0:
                        raise RuntimeError(f"dbt exit {code}")
                elif step == "captions":
                    got = fetch(checkout, max_captions)
                    record.captions_asked, record.captions_with_text = (
                        got.asked,
                        got.with_text,
                    )
                    record.captions_stopped = (
                        "another run is fetching" if got.busy else got.stopped
                    )
                    if got.stopped:
                        raise RuntimeError(got.stopped)
                else:
                    record.loaded = load(checkout)
            except Exception as exc:  # noqa: BLE001 — logged by type only; the later steps still run
                logger.error("Step {} failed ({})", step, type(exc).__name__)
                failed = failed or step
            else:
                record.steps[step] = round((clock() - step_started) / 60, 1)
    except Stopped:
        failed = step
    return finish()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hosting.archive_meetings_nightly",
        description="Bring in the night's new town meetings from archive.org, with their transcripts (#5699).",
    )
    parser.add_argument("--max-captions", type=int, default=MAX_CAPTIONS)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    root = repo_root()
    load_env(root)
    signal.signal(signal.SIGTERM, _on_sigterm)
    signal.signal(signal.SIGINT, _on_sigterm)
    return run_archive_meetings_nightly(
        root=root, max_captions=args.max_captions, dry_run=args.dry_run
    )


if __name__ == "__main__":
    raise SystemExit(main())
