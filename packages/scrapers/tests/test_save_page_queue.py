"""#2767: the save-a-page queue's task building, bot-check refusal, filing and state transitions (no network, no DB)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from scrapers.state_directories import save_page_queue as q
from scrapers.state_directories.crawl import load_index, url_key

DIRECTORY = """<html><head><title>Boroughs</title></head><body>
<a href="https://www.aboroughpa.gov/">A Borough</a>
<a href="https://www.bboroughpa.gov/">B Borough</a>
<a href="/members/c-borough">C Borough</a>
</body></html>"""
BOT_CHECK = "<html><head><title>One moment, please...</title></head><body>Please wait while we check.</body></html>"
NOW = datetime(2026, 12, 16, 3, 0, tzinfo=UTC)


def _index(cache: Path, state: str, *records: dict) -> None:
    d = cache / state
    d.mkdir(parents=True, exist_ok=True)
    with (d / "index.jsonl").open("a") as f:
        for r in records:
            f.write(json.dumps({"fetched_at": "2026-12-01T00:00:00+00:00", "depth": 0, **r}) + "\n")


@pytest.fixture()
def cache(tmp_path: Path) -> Path:
    c = tmp_path / "state_directories"
    _index(
        c,
        "PA",
        {"url": "https://www.boroughs.org/members", "status": "error", "reason": "bot check"},
        {"url": "https://www.boroughs.org/ok", "status": 200},
        {"url": "https://www.boroughs.org/gone", "status": 404},
    )
    _index(
        c,
        "MN",
        {"url": "https://www.lmc.org/a", "status": "robots"},
        {"url": "https://www.lmc.org/b", "status": "blocked", "reason": "403"},
        # Errored once, then saved: the latest record wins, so it is not queued.
        {"url": "https://www.lmc.org/c", "status": "error", "reason": "ReadTimeout"},
        {"url": "https://www.lmc.org/c", "status": 200, "source": "saved_by_owner"},
    )
    (c / "README").mkdir()  # not a state folder
    return c


def test_tasks_come_from_unreadable_pages_only(cache) -> None:
    tasks = q.tasks_from_cache(cache)
    assert [(t.state_code, t.url) for t in tasks] == [
        ("MN", "https://www.lmc.org/a"),
        ("MN", "https://www.lmc.org/b"),
        ("PA", "https://www.boroughs.org/members"),
    ]
    assert all(t.status == "todo" and t.kind == "state_directory" for t in tasks)
    assert [t.reason for t in tasks] == ["robots", "blocked: 403", "error: bot check"]


def test_tasks_can_be_limited_to_states(cache) -> None:
    assert [t.state_code for t in q.tasks_from_cache(cache, ["pa"])] == ["PA"]
    assert q.tasks_from_cache(cache.parent / "missing") == []


def test_submit_files_the_page_and_counts_links(cache) -> None:
    task = q.tasks_from_cache(cache, ["PA"])[0]
    done = q.submit(task, DIRECTORY, cache_dir=cache, now=NOW)
    assert done.status == "done" and done.links_found == 3 and done.submitted_at == NOW
    saved = Path(done.saved_path)
    assert saved == cache / "PA" / f"{url_key(task.url)}.html" and "B Borough" in saved.read_text()
    rec = load_index(cache / "PA")[task.url]
    assert rec["status"] == 200 and rec["source"] == "saved_by_owner" and rec["fetched_at"] == NOW.isoformat()
    # Saved pages drop out of the next build.
    assert q.tasks_from_cache(cache, ["PA"]) == []


def test_a_saved_bot_check_page_is_refused_and_nothing_is_written(cache) -> None:
    task = q.tasks_from_cache(cache, ["PA"])[0]
    with pytest.raises(q.BotCheckPage):
        q.submit(task, BOT_CHECK, cache_dir=cache, now=NOW)
    assert not (cache / "PA" / f"{url_key(task.url)}.html").exists()
    assert load_index(cache / "PA")[task.url]["status"] == "error"


@pytest.mark.parametrize("html", ["", "   \n"])
def test_an_empty_paste_is_refused(cache, html) -> None:
    with pytest.raises(ValueError):
        q.submit(q.tasks_from_cache(cache, ["PA"])[0], html, cache_dir=cache)


def test_an_over_long_paste_is_refused(cache, monkeypatch) -> None:
    monkeypatch.setattr(q, "MAX_PASTE_CHARS", 10)
    with pytest.raises(ValueError, match="over"):
        q.submit(q.tasks_from_cache(cache, ["PA"])[0], DIRECTORY, cache_dir=cache)


def test_state_transitions() -> None:
    t = q.SavedPageTask(url="https://x.example/a", state_code="PA", kind="state_directory", reason="error")
    skipped = q.skip(t)
    assert skipped.status == "skipped"
    assert q.reopen(skipped).status == "todo"
    with pytest.raises(q.TaskStateError):
        q.skip(skipped)
    with pytest.raises(q.TaskStateError):
        q.reopen(t)
    done = q.SavedPageTask(url=t.url, state_code="PA", kind="state_directory", reason="error", status="done")
    for move in (q.skip, q.reopen):
        with pytest.raises(q.TaskStateError):
            move(done)
    with pytest.raises(q.TaskStateError):
        q.submit(done, DIRECTORY)


def test_a_skipped_task_can_still_be_submitted(cache) -> None:
    task = q.skip(q.tasks_from_cache(cache, ["PA"])[0])
    assert q.submit(task, DIRECTORY, cache_dir=cache, now=NOW).status == "done"


def test_one_moment_please_is_a_bot_check() -> None:
    from scrapers.state_directories.crawl import is_bot_check

    assert is_bot_check(BOT_CHECK)
    assert not is_bot_check(DIRECTORY)
