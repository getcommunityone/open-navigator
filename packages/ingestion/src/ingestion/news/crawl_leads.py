"""Hand the top places of the news lead list to the crawl steps that already exist (#1803).

    python -m ingestion.news.crawl_leads --dry-run
    python -m ingestion.news.crawl_leads --max-places 10 --max-videos 10 --max-usd 1.00   # the nightly run

``gold.news_place_lead`` lists the places the headlines name that our crawls do not cover. This module takes
the top ``--max-places`` of them (``crawl`` before ``find_channel``, most meeting headlines first; a place handed
off in the last 7 days is left out) and runs, for each one, the existing CLIs as subprocesses:

1. the video catalog (``load_youtube_events_to_postgres.py``), YouTube, through the VPN only;
2. Jev's title screen (``llm.typesafe.screen_video_meta``), no YouTube;
3. captions (``backfill_jurisdiction_transcripts.py``), YouTube, through the VPN only;
4. Jev's transcript screen (``llm.typesafe.screen_transcripts``), no YouTube.

No ``llm.gemini`` module is run. A ``find_channel`` place first gets a channel search on its own website
(``scrapers.youtube.rescan_homepage_channels --jurisdiction-id``, no YouTube request): a channel its site links
becomes its primary, and the catalog then reads it. A township has no scraped table to search, so it skips this.
When no channel turns up, the run log says ``no_channel_found``.

Nothing is attached by name here: the existing steps' own rules (the catalog's channel gate, Jev's title
screen) decide what a place's videos are.

YouTube rules (#488, #644): ``scrapers.youtube.vpn_guard`` must pass before the first YouTube step, or every
YouTube step is skipped for the night. A child that exits 5 (the VPN dropped) or whose output says YouTube
blocked or rate limited us stops the YouTube steps for the rest of the night; nothing is retried.

Spend: before each Jev step the night's Jev cost is read from ``bronze.bronze_llm_call``
(``provider = 'typesafe'``, today in UTC, tokens times the ``jev-`` price in ``llm.usage.prices``). At
``--max-usd`` the step stops.

Every place gets one row in ``bronze.bronze_news_crawl_lead_run``. A place whose outcome is ``done``,
``no_channel_found`` or ``failed`` is not handed off again for 7 days; a place a night-wide stop cut short
(``stopped_*``) is tried again the next night.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from loguru import logger

from ingestion.news import store

LEAD_TABLE = "gold.news_place_lead"
RUN_TABLE = "bronze.bronze_news_crawl_lead_run"
SKIP_DAYS = 7
KEEP_THRESHOLD = 0.6  # llm.typesafe.keep_decision.DEFAULT_KEEP_THRESHOLD
VPN_EXIT_CODE = 5
DELAY_SECONDS = 10  # the runner's caption delay (youtube_run_priority_states_last_n.sh)
COOKIES_FILE = "youtube_cookies.txt"
REPO_ROOT = Path(__file__).resolve().parents[5]

CATALOG_SCRIPT = "packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py"
CAPTIONS_SCRIPT = "packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py"

OUTCOMES = ("done", "no_channel_found", "stopped_vpn", "stopped_blocked", "stopped_cap", "failed")
REPEAT_SAFE = ("done", "no_channel_found", "failed")  # outcomes that keep a place out for SKIP_DAYS

BLOCK_RE = re.compile(
    r"IP blocked|RequestBlocked|IpBlocked|rate.?limited|Too Many Requests|HTTP Error 429|"
    r"Stopping after \d+ consecutive blocks|Sign in to confirm you.re not a bot",
    re.IGNORECASE,
)

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {RUN_TABLE} (
        news_crawl_lead_run_id text        PRIMARY KEY,
        jurisdiction_id        text        NOT NULL,
        run_date               date        NOT NULL,
        lead_kind              text        NOT NULL,
        outcome                text        NOT NULL,
        videos_cataloged       int,
        videos_kept            int,
        transcripts            int,
        finished_at            timestamptz
    );
"""

UPSERT_RUN_SQL = f"""
    INSERT INTO {RUN_TABLE} (news_crawl_lead_run_id, jurisdiction_id, run_date, lead_kind, outcome,
                             videos_cataloged, videos_kept, transcripts, finished_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (news_crawl_lead_run_id) DO UPDATE SET
        lead_kind = EXCLUDED.lead_kind, outcome = EXCLUDED.outcome,
        videos_cataloged = EXCLUDED.videos_cataloged, videos_kept = EXCLUDED.videos_kept,
        transcripts = EXCLUDED.transcripts, finished_at = EXCLUDED.finished_at
"""

LEADS_SQL = f"""
    SELECT l.jurisdiction_id, l.state_code, l.lead_kind, l.meeting_stories, l.stories, j.jurisdiction_type
    FROM {LEAD_TABLE} l
    LEFT JOIN gold.jurisdictions j ON j.jurisdiction_id = l.jurisdiction_id
    WHERE l.lead_kind IN ('crawl', 'find_channel') AND l.meeting_stories > 0
    ORDER BY l.meeting_stories DESC, (l.lead_kind = 'crawl') DESC, l.stories DESC, l.jurisdiction_id
"""


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    state_code: str
    lead_kind: str
    meeting_stories: int = 0
    stories: int = 0
    jurisdiction_type: str = ""


@dataclass(frozen=True)
class Step:
    name: str
    argv: list[str]
    youtube: bool  # reaches YouTube (VPN rules apply)
    jev: bool      # a paid Jev call (the night's cap applies)


@dataclass
class RunResult:
    returncode: int
    output: str = ""


Runner = Callable[[Sequence[str]], RunResult]


class Db(Protocol):
    """What the step needs from the database. ``PgDb`` is the real one; tests pass a fake."""

    def create_tables(self) -> None: ...
    def leads(self) -> list[Place]: ...
    def recent_handoffs(self, since: date) -> set[str]: ...
    def jev_night(self, day: date) -> tuple[int, float]: ...
    def counts(self, jurisdiction_id: str, limit: int) -> dict[str, int]: ...
    def write_run(self, row: dict[str, Any]) -> None: ...


@dataclass
class Summary:
    places: int = 0
    videos_cataloged: int = 0
    videos_kept: int = 0
    transcripts: int = 0
    outcomes: dict[str, int] = field(default_factory=dict)
    jev_calls: int = 0
    jev_usd: float = 0.0


def run_id(jurisdiction_id: str, run_date: date) -> str:
    """md5 of the jurisdiction id and the run date."""
    return hashlib.md5(f"{jurisdiction_id}|{run_date.isoformat()}".encode()).hexdigest()


def catalog_channel_source(jurisdiction_type: str) -> str:
    """Counties read ``counties-scraped``, other known types ``municipalities-scraped`` (the shell runner's rule)."""
    jtype = (jurisdiction_type or "").strip().lower()
    if jtype == "county":
        return "counties-scraped"
    if jtype and jtype != "unknown":
        return "municipalities-scraped"
    return "auto"


def rescan_type(jurisdiction_type: str) -> str:
    """The rescan's table for this jurisdiction type, or "" when it has none (townships, school districts)."""
    jtype = (jurisdiction_type or "").strip().lower()
    if jtype == "county":
        return "county"
    if jtype in ("municipality", "city", "town"):
        return "municipality"
    return ""


def build_steps(
    place: Place, *, max_videos: int, python: str = sys.executable, cookies: bool = False
) -> list[Step]:
    """The existing CLIs for one place, in order. Nothing here names a Gemini module."""
    jid, n = place.jurisdiction_id, str(max_videos)
    captions = [
        python, CAPTIONS_SCRIPT, "--jurisdiction-id", jid, "--state", place.state_code,
        "--newest", n, "--order-by", "published_at", "--delay", str(DELAY_SECONDS),
        # The caption API only (#2023): on December 5, 2026 yt-dlp's subtitle endpoint was blocked twice on the
        # VPN exit while the caption API kept working for the backfill on the same exit. A video with no API
        # captions is left for the backfill rather than fetched with yt-dlp.
        "--transcript-source", "api-only",
    ]
    if cookies:
        captions += ["--cookies", COOKIES_FILE]
    search: list[Step] = []
    if place.lead_kind == "find_channel" and rescan_type(place.jurisdiction_type):
        search = [Step("website_channel_search", [
            python, "-m", "scrapers.youtube.rescan_homepage_channels", "--jurisdiction-id", jid,
            "--types", rescan_type(place.jurisdiction_type), "--source", "websites", "--rescan", "--apply",
        ], youtube=False, jev=False)]
    return search + [
        Step("catalog", [
            python, CATALOG_SCRIPT, "--jurisdiction-id", jid, "--states", place.state_code,
            "--max-videos", n, "--skip-transcripts",
            "--channel-source", catalog_channel_source(place.jurisdiction_type),
        ], youtube=True, jev=False),
        Step("title_screen", [
            python, "-m", "llm.typesafe.screen_video_meta", "--jurisdiction-id", jid, "--limit", n,
        ], youtube=False, jev=True),
        Step("captions", captions, youtube=True, jev=False),
        Step("transcript_screen", [
            python, "-m", "llm.typesafe.screen_transcripts", "--jurisdiction-id", jid, "--limit", n,
        ], youtube=False, jev=True),
    ]


VPN_GUARD_ARGV = [sys.executable, "-m", "scrapers.youtube.vpn_guard"]


def pick_places(leads: Sequence[Place], recent: set[str], max_places: int) -> list[Place]:
    """Leads in the order given (the SQL orders them), minus places handed off recently, at most ``max_places``."""
    return [p for p in leads if p.jurisdiction_id not in recent][: max(max_places, 0)]


def subprocess_runner(env: dict[str, str] | None = None) -> Runner:
    """Run an argv from the repo root; return its exit code and combined output (echoed to the log)."""
    child_env = dict(os.environ if env is None else env)
    child_env["PYTHONPATH"] = os.pathsep.join(p for p in (str(REPO_ROOT), child_env.get("PYTHONPATH", "")) if p)

    def run(argv: Sequence[str]) -> RunResult:
        proc = subprocess.run(
            list(argv), cwd=REPO_ROOT, env=child_env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        )
        for line in proc.stdout.splitlines()[-40:]:
            logger.info("  | {}", line)
        return RunResult(proc.returncode, proc.stdout)

    return run


class PgDb:
    """The warehouse, through psycopg2."""

    def __init__(self, dsn: str | None = None) -> None:
        self.conn = store.connect(dsn)

    def _has(self, table: str) -> bool:
        with self.conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s)", (table,))
            return cur.fetchone()[0] is not None

    def create_tables(self) -> None:
        with self.conn.cursor() as cur:
            cur.execute(CREATE_SQL)
        self.conn.commit()

    def leads(self) -> list[Place]:
        with self.conn.cursor() as cur:
            cur.execute(LEADS_SQL)
            return [Place(r[0], r[1] or "", r[2], int(r[3] or 0), int(r[4] or 0), r[5] or "") for r in cur.fetchall()]

    def recent_handoffs(self, since: date) -> set[str]:
        if not self._has(RUN_TABLE):
            return set()
        with self.conn.cursor() as cur:
            cur.execute(
                f"SELECT DISTINCT jurisdiction_id FROM {RUN_TABLE} WHERE run_date >= %s AND outcome = ANY(%s)",
                (since, list(REPEAT_SAFE)),
            )
            return {r[0] for r in cur.fetchall()}

    def jev_night(self, day: date) -> tuple[int, float]:
        """Jev calls and their cost today (UTC): tokens times the ``jev-`` price. A call with no price counts as 0."""
        from llm.usage.prices import call_cost_usd, load_prices

        prices = load_prices()
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT called_at, model, api_mode, input_token_count, cached_input_token_count, "
                "output_token_count, thinking_token_count FROM bronze.bronze_llm_call "
                "WHERE provider = 'typesafe' AND (called_at AT TIME ZONE 'UTC')::date = %s",
                (day,),
            )
            rows = cur.fetchall()
        total = 0.0
        for called_at, model, api_mode, tin, cached, tout, think in rows:
            row = {
                "called_at": called_at.astimezone(UTC).isoformat() if called_at else None,
                "model": model, "api_mode": api_mode or "interactive", "input_token_count": tin,
                "cached_input_token_count": cached, "output_token_count": tout, "thinking_token_count": think,
            }
            total += call_cost_usd(row, prices) or 0.0
        return len(rows), total

    def counts(self, jurisdiction_id: str, limit: int) -> dict[str, int]:
        """Videos held, videos Jev's title screen keeps among the newest ``limit``, and transcripts held."""
        from llm.typesafe.screen_video_meta import QUESTION_VERSION, TABLE

        out = {"videos": 0, "kept": 0, "transcripts": 0}
        with self.conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM bronze.bronze_event_youtube WHERE jurisdiction_id = %s", (jurisdiction_id,))
            out["videos"] = int(cur.fetchone()[0])
            cur.execute(
                "SELECT count(*) FROM bronze.bronze_event_youtube_transcript t "
                "JOIN bronze.bronze_event_youtube e ON e.video_id = t.video_id "
                "WHERE e.jurisdiction_id = %s AND t.has_transcript IS TRUE AND COALESCE(t.raw_text, '') <> ''",
                (jurisdiction_id,),
            )
            out["transcripts"] = int(cur.fetchone()[0])
        if self._has(TABLE):
            from llm.typesafe.screen_transcripts import meeting_keep_p

            with self.conn.cursor() as cur:
                cur.execute(
                    f"SELECT s.meeting_kind_probabilities FROM {TABLE} s "
                    "JOIN (SELECT video_id FROM bronze.bronze_event_youtube WHERE jurisdiction_id = %s "
                    "      ORDER BY published_at DESC NULLS LAST LIMIT %s) e ON e.video_id = s.video_id "
                    "WHERE s.question_version = %s",
                    (jurisdiction_id, limit, QUESTION_VERSION),
                )
                for (probs,) in cur.fetchall():
                    keep = meeting_keep_p(probs)
                    if keep is not None and keep >= KEEP_THRESHOLD:
                        out["kept"] += 1
        return out

    def write_run(self, row: dict[str, Any]) -> None:
        with self.conn.cursor() as cur:
            cur.execute(UPSERT_RUN_SQL, (
                row["news_crawl_lead_run_id"], row["jurisdiction_id"], row["run_date"], row["lead_kind"],
                row["outcome"], row["videos_cataloged"], row["videos_kept"], row["transcripts"], row["finished_at"],
            ))
        self.conn.commit()


def _blocked(result: RunResult) -> bool:
    return bool(BLOCK_RE.search(result.output or ""))


@dataclass
class Night:
    """State that lasts the whole night: has YouTube been stopped, and why."""

    youtube_stop: str = ""   # "", "stopped_vpn" or "stopped_blocked"
    capped: bool = False


def handle_place(
    place: Place, *, db: Db, runner: Runner, night: Night, max_videos: int, max_usd: float,
    today: date, now: Callable[[], datetime], cookies: bool, python: str = sys.executable,
) -> dict[str, Any]:
    """Run one place's steps and write its run-log row. Returns the row."""
    before = db.counts(place.jurisdiction_id, max_videos)
    stop = ""
    failed = False
    for step in build_steps(place, max_videos=max_videos, python=python, cookies=cookies):
        if night.capped:
            stop = "stopped_cap"
            break
        if step.youtube and night.youtube_stop:
            logger.warning("{}: {} skipped ({})", place.jurisdiction_id, step.name, night.youtube_stop)
            continue
        if step.jev:
            calls, usd = db.jev_night(today)
            if usd >= max_usd:
                night.capped = True
                stop = "stopped_cap"
                logger.warning("Jev spend {:.4f} USD reached the cap {:.2f} after {} call(s)", usd, max_usd, calls)
                break
        logger.info("{}: {}", place.jurisdiction_id, step.name)
        result = runner(step.argv)
        if step.youtube and result.returncode == VPN_EXIT_CODE:
            night.youtube_stop = "stopped_vpn"
        elif step.youtube and _blocked(result):
            night.youtube_stop = "stopped_blocked"
        elif result.returncode != 0:
            failed = True
            logger.error("{}: {} exited {}", place.jurisdiction_id, step.name, result.returncode)
            break
        if night.youtube_stop and step.youtube:
            stop = night.youtube_stop
    after = db.counts(place.jurisdiction_id, max_videos)
    cataloged = max(after["videos"] - before["videos"], 0)
    if stop:
        outcome = stop
    elif night.youtube_stop:
        outcome = night.youtube_stop
    elif failed:
        outcome = "failed"
    elif place.lead_kind == "find_channel" and after["videos"] == 0:
        outcome = "no_channel_found"
    else:
        outcome = "done"
    row = {
        "news_crawl_lead_run_id": run_id(place.jurisdiction_id, today),
        "jurisdiction_id": place.jurisdiction_id, "run_date": today, "lead_kind": place.lead_kind,
        "outcome": outcome, "videos_cataloged": cataloged, "videos_kept": after["kept"],
        "transcripts": max(after["transcripts"] - before["transcripts"], 0), "finished_at": now(),
    }
    db.write_run(row)
    return row


def run(
    *, db: Db, runner: Runner, max_places: int = 10, max_videos: int = 10, max_usd: float = 1.0,
    dry_run: bool = False, now: Callable[[], datetime] = lambda: datetime.now(UTC),
    cookies: bool | None = None, python: str = sys.executable, out: Callable[[str], None] = print,
) -> Summary:
    """The whole step. ``db``, ``runner`` and ``now`` are passed in so a test runs without a database or process."""
    today = now().astimezone(UTC).date()
    if cookies is None:
        cookies = (REPO_ROOT / COOKIES_FILE).exists()
    places = pick_places(db.leads(), db.recent_handoffs(today - timedelta(days=SKIP_DAYS)), max_places)
    summary = Summary(places=len(places))
    if dry_run:
        out(f"{len(places)} place(s) would be handed off (max {max_places}, {max_videos} videos each, cap {max_usd:.2f} USD)")
        out("before the first YouTube step: " + " ".join(["python", *VPN_GUARD_ARGV[1:]]))
        for p in places:
            out(f"{p.jurisdiction_id} ({p.state_code}) {p.lead_kind} meeting_stories={p.meeting_stories} stories={p.stories}")
            for step in build_steps(p, max_videos=max_videos, python="python", cookies=cookies):
                out(f"  {step.name}: " + " ".join(step.argv))
        return summary
    db.create_tables()
    night = Night()
    if places:
        guard = runner(VPN_GUARD_ARGV)
        if guard.returncode != 0:
            night.youtube_stop = "stopped_vpn"
            logger.warning("vpn_guard failed (exit {}): every YouTube step is skipped tonight", guard.returncode)
    for place in places:
        row = handle_place(
            place, db=db, runner=runner, night=night, max_videos=max_videos, max_usd=max_usd,
            today=today, now=now, cookies=cookies, python=python,
        )
        outcome = row["outcome"]
        summary.outcomes[outcome] = summary.outcomes.get(outcome, 0) + 1
        summary.videos_cataloged += row["videos_cataloged"]
        summary.videos_kept += row["videos_kept"]
        summary.transcripts += row["transcripts"]
        logger.info("{}: {}", place.jurisdiction_id, outcome)
    summary.jev_calls, summary.jev_usd = db.jev_night(today) if places else (0, 0.0)
    return summary


def main(argv: list[str] | None = None, *, runner: Runner | None = None, db: Db | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hand the top places of gold.news_place_lead to the crawl steps.")
    parser.add_argument("--max-places", type=int, default=10)
    parser.add_argument("--max-videos", type=int, default=10)
    parser.add_argument("--max-usd", type=float, default=1.00, help="Stop the Jev steps at this much Jev spend tonight.")
    parser.add_argument("--dry-run", action="store_true", help="Print the places and commands; run and write nothing.")
    parser.add_argument("--dsn", default="", help="Postgres URL (default: local warehouse).")
    args = parser.parse_args(argv)
    for name in ("max_places", "max_videos"):
        if getattr(args, name) < 1:
            parser.error(f"--{name.replace('_', '-')} must be at least 1")
    from dotenv import load_dotenv

    load_dotenv()
    child_env = dict(os.environ)
    if args.dsn:
        child_env["DATABASE_URL"] = args.dsn  # not on argv, so it is never printed
    db = db or PgDb(args.dsn or None)
    runner = runner or subprocess_runner(child_env)
    summary = run(
        db=db, runner=runner, max_places=args.max_places, max_videos=args.max_videos, max_usd=args.max_usd,
        dry_run=args.dry_run,
    )
    if args.dry_run:
        return 0
    logger.success(
        "{} place(s) handed off {}; {} video(s) cataloged, {} kept by Jev's title screen, {} transcript(s); "
        "Jev tonight: {} call(s), {:.4f} USD",
        summary.places, summary.outcomes, summary.videos_cataloged, summary.videos_kept, summary.transcripts,
        summary.jev_calls, summary.jev_usd,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
