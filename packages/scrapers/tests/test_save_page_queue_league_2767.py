"""#2767: league directory pages that refused us join the save-a-page queue, and a saved one goes to the league
cache. No network, no database."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from scrapers.state_directories import save_page_queue as q
from scrapers.state_directories.crawl import url_key

DIRECTORY = """<html><head><title>Members</title></head><body>
<a href="https://www.examplecityks.gov/">Example City</a>
<a href="/members/other-city">Other City</a>
</body></html>"""
BOT_CHECK = "<html><head><title>One moment, please...</title></head><body>Please wait while we check.</body></html>"
NOW = datetime(2026, 12, 16, 3, 0, tzinfo=UTC)


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


@pytest.fixture()
def league(tmp_path: Path) -> Path:
    root = tmp_path / "leagueofcities"
    # Homepage refused: the league base URL is the task.
    _write(root / "KS" / "cities.json", {
        "league_base_url": "https://www.example-league-ks.org/",
        "extraction_errors": ["homepage_http_403", "too_few_cities:0<5"],
    })  # fmt: skip
    _write(root / "KS" / "pages_index.json", {"pages": []})
    # Homepage read, two directory pages refused, one read, one skipped as XML.
    _write(root / "OH" / "cities.json", {"league_base_url": "https://www.example-league-oh.org/", "extraction_errors": []})
    _write(root / "OH" / "pages_index.json", {"pages": [
        {"url": "https://www.example-league-oh.org/", "http_status": 200, "bytes": 100},
        {"url": "https://www.example-league-oh.org/members", "http_status": 0, "bytes": 0, "error": "fetch_failed"},
        {"url": "https://www.example-league-oh.org/directory", "http_status": 429, "bytes": 0, "error": "fetch_failed"},
        {"url": "https://www.example-league-oh.org/feed", "http_status": 200, "skipped": "xml_not_html"},
    ]})  # fmt: skip
    _write(root / "AL" / "cities.json", {"league_base_url": "https://www.example-league-al.org/", "extraction_errors": []})
    (root / "_manifest.json").write_text("{}")  # not a state folder
    return root


def test_league_tasks_come_from_refused_homepages_and_pages(league) -> None:
    tasks = q.league_tasks_from_cache(league)
    assert [(t.state_code, t.url, t.reason) for t in tasks] == [
        ("KS", "https://www.example-league-ks.org/", "league homepage: http 403"),
        ("OH", "https://www.example-league-oh.org/directory", "league page: http 429"),
        ("OH", "https://www.example-league-oh.org/members", "league page: no response"),
    ]
    assert {t.kind for t in tasks} == {"league"}
    assert {t.status for t in tasks} == {"todo"}


def test_league_tasks_can_be_limited_to_states(league) -> None:
    assert [t.state_code for t in q.league_tasks_from_cache(league, ["ks"])] == ["KS"]
    assert q.league_tasks_from_cache(league / "missing") == []


def test_submit_files_a_league_page_in_the_league_cache(league, tmp_path) -> None:
    state_cache = tmp_path / "state_directories"
    task = q.league_tasks_from_cache(league, ["KS"])[0]
    done = q.submit(task, DIRECTORY, cache_dir=state_cache, league_dir=league, now=NOW)
    saved = league / "KS" / "saved_pages" / f"{url_key(task.url)}.html"
    assert done.status == "done" and done.saved_path == str(saved) and done.links_found == 2
    assert saved.read_text(encoding="utf-8").startswith("<html>")
    rec = json.loads((league / "KS" / "saved_pages" / "index.jsonl").read_text().splitlines()[0])
    assert rec == {"url": task.url, "status": 200, "fetched_at": NOW.isoformat(), "file": saved.name,
                   "source": "saved_by_owner"}  # fmt: skip
    assert not state_cache.exists()  # nothing went to the state-directory cache
    # Saved, so the next build doesn't queue it again.
    assert q.league_tasks_from_cache(league, ["KS"]) == []


def test_a_saved_league_bot_check_page_is_refused_and_nothing_is_written(league) -> None:
    task = q.league_tasks_from_cache(league, ["OH"])[0]
    with pytest.raises(q.BotCheckPage):
        q.submit(task, BOT_CHECK, league_dir=league, now=NOW)
    assert not (league / "OH" / "saved_pages").exists()


def test_a_broken_cache_file_is_skipped(league) -> None:
    (league / "OH" / "pages_index.json").write_text("not json")
    assert [t.state_code for t in q.league_tasks_from_cache(league)] == ["KS"]
