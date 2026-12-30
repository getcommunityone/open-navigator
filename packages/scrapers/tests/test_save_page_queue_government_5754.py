"""Government websites that turned us away: saving one, and following an old address to the official one (#5754)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from scrapers.state_directories import save_page_queue as q

NOW = datetime(2026, 12, 30, tzinfo=UTC)
OLD = "http://www.cityofexample.test/"
POINTER = """<html><body><p>If you have any questions about this domain name, <a href="/contact">contact us</a>.</p>
<p><a href="https://examplega.test/">Visit The Official City of Example, Georgia Website</a></p></body></html>"""
HOME = """<html><body><a href="https://examplega.portal.civicclerk.com/">Meetings</a>
<a href="https://www.youtube.com/channel/UCaaaaaaaaaaaaaaaaaaaaaa">Video</a></body></html>"""
BOT_CHECK = "<html><head><title>Just a moment...</title></head><body>challenge-platform</body></html>"


def _task(**kw) -> q.SavedPageTask:
    return q.SavedPageTask(**{"url": OLD, "state_code": "GA", "kind": "government_site", "reason": "x", "task_id": 1,
                              "jurisdiction_id": "example_1300000", **kw})


def test_an_old_page_that_names_the_official_site_points_there() -> None:
    assert q.official_site_pointer(POINTER, OLD) == "https://examplega.test/"
    near = '<p>The official website is now at <a href="https://examplega.test">examplega.test</a></p>'
    assert q.official_site_pointer(near, OLD) == "https://examplega.test"


@pytest.mark.parametrize(
    "html",
    [
        '<a href="https://www.facebook.com/example">Official site</a>',
        '<a href="https://www.godaddy.com/x">Official website</a>',
        '<a href="https://www.cityofexample.test/home">Official website</a>',  # the same site
        '<a href="https://partner.test/">Visit our partner</a>',
        '<a href="https://a.test/">Official website</a><a href="https://b.test/">Official website</a>',  # which one?
        '<a href="mailto:x@y.test">Official website</a>',
        "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(20)) + '<a href="https://zoo.test/">Official website</a>',
        "",
    ],
)
def test_other_pages_point_nowhere(html) -> None:
    assert q.official_site_pointer(html, OLD) is None


def test_a_saved_home_page_is_filed_with_its_meeting_links(tmp_path: Path) -> None:
    done = q.submit(_task(), HOME, site_dir=tmp_path, now=NOW)
    assert done.status == "done" and done.correct_url is None
    assert {s.platform for s in done.sources} == {"civicclerk", "youtube"}
    assert Path(done.saved_path).parent == tmp_path / "GA"
    assert (tmp_path / "GA" / "index.jsonl").read_text().count("\n") == 1


def test_a_saved_pointer_page_gives_the_right_address(tmp_path: Path) -> None:
    assert q.submit(_task(), POINTER, site_dir=tmp_path, now=NOW).correct_url == "https://examplega.test/"


def test_a_pasted_bot_check_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    with pytest.raises(q.BotCheckPage):
        q.submit(_task(), BOT_CHECK, site_dir=tmp_path, now=NOW)
    assert list(tmp_path.iterdir()) == []


def test_a_person_can_give_the_right_address() -> None:
    done = q.set_address(_task(), " examplega.test ", now=NOW)
    assert (done.status, done.correct_url, done.submitted_at) == ("done", "https://examplega.test", NOW)


@pytest.mark.parametrize("url", ["", "hello", "javascript:alert(1)", "a b.test", "https://facebook.com/x", OLD, "me@x.test"])
def test_a_wrong_address_is_refused(url) -> None:
    with pytest.raises(ValueError):
        q.set_address(_task(), url)


def test_only_an_open_government_task_takes_an_address() -> None:
    with pytest.raises(q.TaskStateError):
        q.set_address(_task(status="done"), "https://examplega.test")
    with pytest.raises(q.TaskStateError):
        q.set_address(_task(kind="league"), "https://examplega.test")


class _Cur:
    rowcount = 1

    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))


class _Conn:
    def __init__(self):
        self.log = []

    def cursor(self):
        return _Cur(self.log)

    def commit(self):
        pass


def test_saving_puts_the_links_where_the_nightly_reader_looks(tmp_path: Path) -> None:
    conn = _Conn()
    q.TaskStore(conn).save(q.submit(_task(), HOME, site_dir=tmp_path, now=NOW))
    rows = [p for sql, p in conn.log if sql is q.SOURCE_SQL]
    assert {r[2] for r in rows} == {"civicclerk", "youtube"}
    # The site survey clears a place's rows unless found_on ends in "_sweep"; a person's save must stay.
    assert all(r[0] == "example_1300000" and r[5].endswith("_sweep") for r in rows)
