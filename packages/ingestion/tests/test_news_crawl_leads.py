"""Tests for ingestion.news.crawl_leads (#1803): no network, no database, no subprocess, no sleep."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest
from ingestion.news import crawl_leads as cl
from ingestion.news.crawl_leads import Place, RunResult

NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
PY = "python"

CRAWL = Place("tulsa_4075000", "OK", "crawl", 3, 5, "city")
COUNTY = Place("tuscaloosa_county_01125", "AL", "crawl", 2, 2, "county")
FIND = Place("wheeling_5486452", "WV", "find_channel", 2, 2, "city")


class FakeDb:
    def __init__(self, leads: list[Place], recent: set[str] | None = None, usd: float = 0.0) -> None:
        self._leads, self._recent, self.usd = leads, recent or set(), usd
        self.rows: list[dict[str, Any]] = []
        self.created = False
        self.since: date | None = None
        self.videos = {"videos": 0, "kept": 0, "transcripts": 0}
        self.after = {"videos": 4, "kept": 2, "transcripts": 1}
        self.calls = 0

    def create_tables(self) -> None:
        self.created = True

    def leads(self) -> list[Place]:
        return list(self._leads)

    def recent_handoffs(self, since: date) -> set[str]:
        self.since = since
        return set(self._recent)

    def jev_night(self, day: date) -> tuple[int, float]:
        return self.calls, self.usd

    def counts(self, jurisdiction_id: str, limit: int) -> dict[str, int]:
        return dict(self.after if self.rows_for(jurisdiction_id) else self.videos)

    def rows_for(self, jid: str) -> bool:
        return getattr(self, "_started", set()) >= {jid}

    def write_run(self, row: dict[str, Any]) -> None:
        self.rows.append(row)


class Recorder:
    """A runner that records argv and answers from a script keyed on a substring of the command."""

    def __init__(self, db: FakeDb | None = None, exits: dict[str, int] | None = None,
                 outputs: dict[str, str] | None = None, on_call: Any = None) -> None:
        self.argvs: list[list[str]] = []
        self.exits, self.outputs, self.db, self.on_call = exits or {}, outputs or {}, db, on_call

    def __call__(self, argv: Any) -> RunResult:
        argv = list(argv)
        self.argvs.append(argv)
        text = " ".join(argv)
        if self.db is not None and "--jurisdiction-id" in argv:
            self.db._started = getattr(self.db, "_started", set()) | {argv[argv.index("--jurisdiction-id") + 1]}
        if self.on_call:
            self.on_call(argv)
        for key, code in self.exits.items():
            if key in text:
                return RunResult(code, self.outputs.get(key, ""))
        return RunResult(0, "")

    def joined(self) -> list[str]:
        return [" ".join(a) for a in self.argvs]


def run(db: FakeDb, runner: Recorder, **kw: Any) -> cl.Summary:
    return cl.run(db=db, runner=runner, now=lambda: NOW, cookies=False, python=PY, out=lambda _: None, **kw)


def test_pick_order_and_seven_day_skip() -> None:
    leads = [Place("a", "AL", "crawl", 5, 5), Place("b", "AL", "crawl", 4, 4), Place("c", "AL", "find_channel", 4, 9),
             Place("d", "AL", "crawl", 1, 1)]
    picked = cl.pick_places(leads, {"b"}, 2)
    assert [p.jurisdiction_id for p in picked] == ["a", "c"]
    db = FakeDb(leads, recent={"a"})
    rec = Recorder(db)
    run(db, rec, max_places=2)
    assert db.since == date(2026, 11, 28)  # seven days before the run date
    assert [r["jurisdiction_id"] for r in db.rows] == ["b", "c"]


def test_lead_sql_orders_crawl_before_find_channel() -> None:
    sql = " ".join(cl.LEADS_SQL.split())
    assert "ORDER BY l.meeting_stories DESC, (l.lead_kind = 'crawl') DESC, l.stories DESC, l.jurisdiction_id" in sql
    assert "lead_kind IN ('crawl', 'find_channel')" in sql and "meeting_stories > 0" in sql


def test_crawl_place_argv() -> None:
    steps = cl.build_steps(CRAWL, max_videos=10, python=PY, cookies=True)
    assert [s.name for s in steps] == ["catalog", "title_screen", "captions", "transcript_screen"]
    assert steps[0].argv == [
        PY, "packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py",
        "--jurisdiction-id", "tulsa_4075000", "--states", "OK", "--max-videos", "10", "--skip-transcripts",
        "--channel-source", "municipalities-scraped"]
    assert steps[1].argv == [PY, "-m", "llm.typesafe.screen_video_meta", "--jurisdiction-id", "tulsa_4075000",
                             "--limit", "10"]
    assert steps[2].argv == [
        PY, "packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py",
        "--jurisdiction-id", "tulsa_4075000", "--state", "OK", "--newest", "10", "--order-by", "published_at",
        "--delay", "10", "--transcript-source", "api-only", "--cookies", "youtube_cookies.txt"]
    assert steps[3].argv == [PY, "-m", "llm.typesafe.screen_transcripts", "--jurisdiction-id", "tulsa_4075000",
                             "--limit", "10"]
    assert [(s.youtube, s.jev) for s in steps] == [(True, False), (False, True), (True, False), (False, True)]


def test_county_uses_counties_scraped_and_no_cookies_flag_when_absent() -> None:
    steps = cl.build_steps(COUNTY, max_videos=5, python=PY, cookies=False)
    assert steps[0].argv[-2:] == ["--channel-source", "counties-scraped"]
    assert "--cookies" not in steps[2].argv


def test_find_channel_place_first_searches_its_own_website_and_is_recorded_no_channel_found() -> None:
    db = FakeDb([FIND])
    db.after = {"videos": 0, "kept": 0, "transcripts": 0}
    rec = Recorder(db)
    run(db, rec, max_places=1)
    cmds = rec.joined()
    assert cmds[0] == f"{PY} -m scrapers.youtube.vpn_guard".replace(PY, cl.VPN_GUARD_ARGV[0])
    assert rec.argvs[1] == [PY, "-m", "scrapers.youtube.rescan_homepage_channels", "--jurisdiction-id",
                            FIND.jurisdiction_id, "--types", "municipality", "--source", "websites",
                            "--rescan", "--apply"]
    assert cmds[2].endswith("--channel-source municipalities-scraped")
    assert db.rows[0]["outcome"] == "no_channel_found" and db.rows[0]["lead_kind"] == "find_channel"


def test_failing_vpn_guard_skips_all_youtube_steps() -> None:
    db = FakeDb([CRAWL, FIND])
    rec = Recorder(db, exits={"vpn_guard": 5})
    run(db, rec)
    cmds = rec.joined()
    assert not any("load_youtube_events" in c or "backfill_jurisdiction" in c for c in cmds)
    assert [r["outcome"] for r in db.rows] == ["stopped_vpn", "stopped_vpn"]
    assert cl.VPN_GUARD_ARGV in rec.argvs


def test_child_exit_5_stops_remaining_youtube_steps() -> None:
    db = FakeDb([CRAWL, COUNTY])
    rec = Recorder(db, exits={"load_youtube_events_to_postgres.py": 5})
    run(db, rec)
    cmds = rec.joined()
    assert sum("load_youtube_events" in c for c in cmds) == 1  # no catalog for the second place
    assert not any("backfill_jurisdiction" in c for c in cmds)
    assert [r["outcome"] for r in db.rows] == ["stopped_vpn", "stopped_vpn"]
    assert not any("--jurisdiction-id" in a and "YOUTUBE_REQUIRE_VPN" in " ".join(a) for a in rec.argvs)


def test_block_in_output_stops_the_night_youtube_steps() -> None:
    db = FakeDb([CRAWL, COUNTY])
    rec = Recorder(db, exits={"backfill_jurisdiction": 0}, outputs={"backfill_jurisdiction": "Stopping after 8 consecutive blocks"})
    run(db, rec)
    assert sum("backfill_jurisdiction" in c for c in rec.joined()) == 1
    assert [r["outcome"] for r in db.rows] == ["stopped_blocked", "stopped_blocked"]


def test_cap_stops_the_jev_steps() -> None:
    db = FakeDb([CRAWL, COUNTY], usd=1.00)
    rec = Recorder(db)
    run(db, rec, max_usd=1.00)
    cmds = rec.joined()
    assert not any("llm.typesafe" in c for c in cmds)
    assert [r["outcome"] for r in db.rows] == ["stopped_cap", "stopped_cap"]


def test_cap_reached_midway_stops_later_jev_steps() -> None:
    db = FakeDb([CRAWL])

    def spend(argv: list[str]) -> None:
        if "screen_video_meta" in " ".join(argv):
            db.usd = 1.5

    rec = Recorder(db, on_call=spend)
    run(db, rec, max_usd=1.00)
    cmds = rec.joined()
    assert sum("screen_video_meta" in c for c in cmds) == 1
    assert not any("screen_transcripts" in c for c in cmds)
    assert db.rows[0]["outcome"] == "stopped_cap"


def test_no_command_names_gemini() -> None:
    db = FakeDb([CRAWL, COUNTY, FIND])
    rec = Recorder(db)
    run(db, rec)
    assert rec.argvs and not any("gemini" in " ".join(a).lower() for a in rec.argvs)


def test_dry_run_runs_and_writes_nothing() -> None:
    db = FakeDb([CRAWL, FIND])
    rec = Recorder(db)
    lines: list[str] = []
    cl.run(db=db, runner=rec, now=lambda: NOW, cookies=False, python=PY, dry_run=True, out=lines.append)
    assert rec.argvs == [] and db.rows == [] and db.created is False
    text = "\n".join(lines)
    assert "tulsa_4075000" in text and "screen_video_meta" in text and "vpn_guard" in text
    assert "rescan_homepage_channels --jurisdiction-id" in text


def test_one_row_per_place_with_outcomes_and_counts() -> None:
    db = FakeDb([CRAWL, COUNTY])
    rec = Recorder(db, exits={"tuscaloosa_county_01125": 1})
    summary = run(db, rec)
    assert db.created
    assert [r["jurisdiction_id"] for r in db.rows] == ["tulsa_4075000", "tuscaloosa_county_01125"]
    assert [r["outcome"] for r in db.rows] == ["done", "failed"]
    first = db.rows[0]
    assert (first["videos_cataloged"], first["videos_kept"], first["transcripts"]) == (4, 2, 1)
    assert first["run_date"] == date(2026, 12, 5) and first["finished_at"] == NOW
    assert first["news_crawl_lead_run_id"] == cl.run_id("tulsa_4075000", date(2026, 12, 5))
    assert len(first["news_crawl_lead_run_id"]) == 32
    assert summary.outcomes == {"done": 1, "failed": 1}


def test_catalog_channel_source() -> None:
    assert cl.catalog_channel_source("county") == "counties-scraped"
    assert cl.catalog_channel_source("city") == "municipalities-scraped"
    assert cl.catalog_channel_source("") == "auto"


def test_main_rejects_zero_caps() -> None:
    with pytest.raises(SystemExit):
        cl.main(["--max-places", "0", "--dry-run"], runner=Recorder(), db=FakeDb([]))


def test_only_a_find_channel_place_gets_the_website_search_and_it_is_not_a_youtube_or_jev_step() -> None:
    crawl_steps = cl.build_steps(CRAWL, max_videos=10, python=PY, cookies=False)
    assert not any("rescan_homepage_channels" in " ".join(s.argv) for s in crawl_steps)
    find_steps = cl.build_steps(FIND, max_videos=10, python=PY, cookies=False)
    assert find_steps[0].name == "website_channel_search"
    assert (find_steps[0].youtube, find_steps[0].jev) == (False, False)


def test_a_place_of_a_type_the_rescan_does_not_know_skips_the_website_search() -> None:
    odd = cl.Place("x_1", "PA", "find_channel", 1, 1, "township")
    assert not any("rescan_homepage_channels" in " ".join(s.argv) for s in cl.build_steps(odd, max_videos=10, python=PY))

