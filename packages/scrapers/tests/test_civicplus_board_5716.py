"""CivicPlus Agenda Center files keep their board and title (#5716). No network: fixture + httpx.MockTransport.

``fixtures/platforms/civicplus_agenda_center.html`` is a trimmed copy of a real town page: three boards, one day each.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import httpx
import pytest
from scrapers.platforms import public_portals
from scrapers.platforms import run as run_mod
from scrapers.platforms.discover import PortalTarget, missing_board_targets
from scrapers.platforms.http import PoliteClient
from scrapers.platforms.public_portals import BOARD_NOTE, meetings_from_agenda_center
from scrapers.platforms.store import (
    MEETING_COLS,
    MEETING_FILL,
    MEETING_TABLE,
    _upsert_sql,
)

PLATFORM = "civicplus_agenda_center"
PAGE = (Path(__file__).parent / "fixtures" / "platforms" / "civicplus_agenda_center.html").read_text()
BASE = "https://www.townofholliston.us/AgendaCenter"
FILE = "https://www.townofholliston.us/AgendaCenter/ViewFile"


def meetings(html: str = PAGE) -> dict[str, object]:
    found = meetings_from_agenda_center(html, BASE, since=date(2025, 1, 1))
    return {m.meeting_uid.split(":")[1]: m for m in found}


def test_each_file_keeps_its_board_and_title_on_one_day():
    found = meetings()
    assert {i: (m.body_name, m.title) for i, m in found.items()} == {
        "1374": ("Board of Assessors", "Board of Assessors Agenda"),
        "1381": ("Select Board", "*REVISED* Select Board Agenda"),
        "1379": (
            "Youth & Family Services Advisory Committee",
            "Youth & Family Services Advisory Committee Agenda",
        ),
    }
    assert {m.meeting_date for m in found.values()} == {date(2026, 11, 9)}


def test_the_meetings_uids_and_links_are_the_ones_read_before():
    found = meetings()
    assert [m.meeting_uid for m in found.values()] == [
        f"www.townofholliston.us:{i}" for i in ("1374", "1381", "1379")
    ]
    assessors = found["1374"]
    assert assessors.agenda_url == assessors.detail_url == f"{FILE}/Agenda/_11092026-1374"
    assert assessors.minutes_url == f"{FILE}/Minutes/_11092026-1374"
    assert found["1381"].minutes_url is None


def test_a_file_with_only_minutes_takes_its_title_from_the_links_name():
    html = PAGE.replace('href="/AgendaCenter/ViewFile/Agenda/_11092026-1374"', 'href="#"')
    assessors = meetings(html)["1374"]
    assert assessors.agenda_url is None and assessors.minutes_url
    assert (assessors.body_name, assessors.title) == ("Board of Assessors", "Board of Assessors Agenda")


def test_a_page_with_no_headings_gives_no_board():
    bare = '<h2>Agenda Center</h2><a href="/AgendaCenter/ViewFile/Agenda/_03022026-9">Agenda</a>'
    (m,) = meetings_from_agenda_center(bare, BASE)
    assert (m.body_name, m.title) == (None, None)


def test_a_list_with_no_heading_of_its_own_gives_no_board():
    # The page's own "Agenda Center" heading and the board above must not be borrowed.
    start = PAGE.index("<h2", PAGE.index('id="cat2"'))
    html = PAGE[:start] + PAGE[PAGE.index("</h2>", start) + len("</h2>"):]
    found = meetings(html)
    assert found["1374"].body_name is None
    assert found["1374"].title == "Board of Assessors Agenda"
    assert found["1381"].body_name == "Select Board"


def test_a_page_the_name_reader_cannot_take_keeps_its_files(monkeypatch):
    def broken(html):
        raise ValueError("bad markup")

    monkeypatch.setattr(public_portals, "agenda_center_names", broken)
    found = meetings()
    assert len(found) == 3 and all(m.body_name is None and m.agenda_url for m in found.values())


def _client(handler) -> PoliteClient:
    return PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0,
                        use_vpn_bypass=False)


def _read_page(html: str):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(200, text=html)

    async def go():
        async with _client(handler) as http:
            return await public_portals.read_portal(http, platform=PLATFORM, url=BASE)

    return asyncio.run(go())


def test_the_portal_row_says_the_boards_were_read():
    result = _read_page(PAGE)
    assert result.status == "ok" and result.detail == f"3 meetings, 3 {BOARD_NOTE}"
    empty = _read_page("<h2>Agenda Center</h2>")  # no files: nothing to read again
    assert empty.status == "empty" and empty.detail == f"0 meetings, 0 {BOARD_NOTE}"


def test_files_with_no_board_leave_the_portal_to_be_read_again(monkeypatch):
    bare = '<a href="/AgendaCenter/ViewFile/Agenda/_03022026-9">Agenda</a>'
    assert _read_page(bare).detail == "1 meetings"

    def broken(html):
        raise ValueError("bad markup")

    monkeypatch.setattr(public_portals, "agenda_center_names", broken)
    result = _read_page(PAGE)
    assert result.status == "ok" and result.detail == "3 meetings"


def test_an_upsert_never_clears_a_held_name():
    sql = _upsert_sql(MEETING_TABLE, MEETING_COLS, ("platform", "meeting_uid"), fill=MEETING_FILL)
    for col in ("body_name", "title"):
        assert f"{col} = COALESCE(NULLIF(EXCLUDED.{col}, ''), bronze_platform_meeting.{col})" in sql
    assert "agenda_url = EXCLUDED.agenda_url" in sql
    kept = _upsert_sql(MEETING_TABLE, MEETING_COLS, ("platform", "meeting_uid"),
                       keep=run_mod.BOARD_KEEP, fill=(*MEETING_FILL, *run_mod.BOARD_FILL))
    assert "jurisdiction_id =" not in kept and "state_code =" not in kept
    assert "minutes_url = COALESCE(NULLIF(EXCLUDED.minutes_url, ''), bronze_platform_meeting.minutes_url)" in kept


class _Cursor:
    def __init__(self, rows):
        self.rows, self.sql = rows, []

    def execute(self, sql, params=()):
        self.sql.append((sql, params))

    def fetchone(self):
        return ("public.meeting_source_map",)

    def fetchall(self):
        return self.rows


def test_the_list_to_read_skips_portals_already_read_and_keeps_the_portal_row():
    cur = _Cursor([("a.gov", "https://a.gov/AgendaCenter", "a_1", "MA", "survey", True),
                   ("b.gov", "https://b.gov/AgendaCenter", "b_2", "OH", "landed", False)])
    (a,) = missing_board_targets(cur, PLATFORM, state_code="ma")
    assert (a.portal, a.url, a.jurisdiction_id, a.found_via, a.data_center) == (
        "a.gov", "https://a.gov/AgendaCenter", "a_1", "survey", True)
    sql, params = cur.sql[-1]
    assert "body_name IS NULL" in sql and "ORDER BY r.latest DESC" in sql and BOARD_NOTE in params
    # every %s has its parameter, and no other % is left for psycopg2 to read
    assert sql.count("%s") == len(params) == sql.count("%")


class _Store:
    def __init__(self):
        self.written = []
        self._conn = type("Conn", (), {"cursor": lambda self: object()})()

    def board_counts(self, platform, portals):
        read = [r for r, _, _ in self.written if r.portal in portals]
        named = sum(bool(m.agenda_url) + bool(m.minutes_url) for r in read for m in r.meetings if m.body_name)
        return 4 * len(portals), named

    def write_portal(self, result, *, keep=(), fill=()):
        self.written.append((result, keep, fill))


def _board_run(monkeypatch, tmp_path, handler, hosts, *extra):
    targets = [PortalTarget(PLATFORM, h, "a_1", "MA", url=f"https://{h}/AgendaCenter") for h in hosts]
    monkeypatch.setattr(run_mod, "missing_board_targets", lambda cur, platform, state_code=None: list(targets))
    monkeypatch.setattr(run_mod, "PoliteClient", lambda **kw: _client(handler))
    args = run_mod.build_parser().parse_args(
        ["--platform", PLATFORM, "--missing-board", "--apply", "--concurrency", "1",
         "--report-dir", str(tmp_path), *extra])
    store = _Store()
    return asyncio.run(run_mod.run(args, store)), store


def test_a_board_run_only_fills_honours_the_limit_and_counts(monkeypatch, tmp_path):
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(200, text=PAGE)

    hosts = ["a.example.gov", "b.example.gov", "c.example.gov"]
    summary, store = _board_run(monkeypatch, tmp_path, handler, hosts, "--limit", "2")
    assert seen.count("/AgendaCenter") == 2  # one page per place
    assert [(k, f) for _, k, f in store.written] == [(run_mod.BOARD_KEEP, run_mod.BOARD_FILL)] * 2
    board = summary["board"]
    assert (board["portals_listed"], board["portals_read"], board["portals_with_a_board"], board["portals_left"]) == (
        3, 2, 2, 1)
    assert board["places_read"] == 1  # both portals belong to one government
    assert (board["files_held"], board["files_held_with_a_board"], board["files_newly_named"]) == (8, 8, 8)
    line = run_mod.board_line(board, applied=True)
    assert "2 of 2 portals read (1 places)" in line and "8 of 8 held files at them have a board (8 new)" in line


def test_files_at_a_portal_that_did_not_answer_are_not_counted_as_read(monkeypatch, tmp_path):
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(500 if req.url.host.startswith("down") else 200, text=PAGE)

    summary, _ = _board_run(monkeypatch, tmp_path, handler, ["up.example.gov", "down.example.gov"])
    board = summary["board"]
    assert (board["portals_read"], board["errors"], board["files_held"]) == (1, 1, 4)


def test_a_board_run_stops_after_refusals_in_a_row(monkeypatch, tmp_path):
    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(req.url.host)
        return httpx.Response(429)

    hosts = [f"h{i}.example.gov" for i in range(9)]
    summary, store = _board_run(monkeypatch, tmp_path, handler, hosts)
    assert asked == hosts[: run_mod.STOP_AFTER_REFUSALS]  # each refusing host asked once, then nothing more
    assert summary["board"]["refused"] == run_mod.STOP_AFTER_REFUSALS == len(store.written)
    assert summary["board"]["portals_left"] == 9 - run_mod.STOP_AFTER_REFUSALS


def test_a_board_run_stops_after_refusals_in_all(monkeypatch, tmp_path):
    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(req.url.host)
        return httpx.Response(429) if req.url.host.startswith("no") else httpx.Response(200, text=PAGE)

    # refused, answered, refused, answered ...: never two refusals in a row
    hosts = [f"{kind}{i}.example.gov" for i in range(14) for kind in ("no", "yes")]
    summary, _ = _board_run(monkeypatch, tmp_path, handler, hosts)
    assert summary["board"]["refused"] == run_mod.STOP_AFTER_REFUSALS_IN_ALL == 10
    assert asked == hosts[:19]  # up to the tenth refusal, then nothing more
    assert summary["board"]["portals_left"] == len(hosts) - 19


def test_a_refusal_under_one_name_is_not_tried_under_the_other(monkeypatch, tmp_path):
    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(req.url.host)
        return httpx.Response(429)

    summary, store = _board_run(monkeypatch, tmp_path, handler, ["x.example.gov", "www.x.example.gov"])
    assert asked == ["x.example.gov"]
    assert (summary["board"]["refused"], summary["board"]["portals_left"]) == (1, 1)
    assert [r.portal for r, _, _ in store.written] == ["x.example.gov"]


@pytest.mark.parametrize("extra,expected", [([], 4), (["--concurrency", "9"], 9), (["--concurrency", "16"], 16)])
def test_a_board_run_reads_fewer_hosts_at_once_unless_told(monkeypatch, tmp_path, extra, expected):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(200, text=PAGE)

    monkeypatch.setattr(run_mod, "missing_board_targets", lambda cur, platform, state_code=None: [])
    monkeypatch.setattr(run_mod, "PoliteClient", lambda **kw: _client(handler))
    args = run_mod.build_parser().parse_args(
        ["--platform", PLATFORM, "--missing-board", "--report-dir", str(tmp_path), *extra])
    assert asyncio.run(run_mod.run(args, _Store()))["concurrency"] == expected


def test_both_names_of_one_site_are_read_one_after_the_other(monkeypatch, tmp_path):
    open_now, most = [0], [0]

    async def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        open_now[0] += 1
        most[0] = max(most[0], open_now[0])
        await asyncio.sleep(0.01)
        open_now[0] -= 1
        return httpx.Response(200, text=PAGE)

    summary, _ = _board_run(monkeypatch, tmp_path, handler, ["x.example.gov", "www.x.example.gov"], "--concurrency", "8")
    assert summary["board"]["portals_read"] == 2 and most[0] == 1


@pytest.mark.parametrize("argv", [
    ["--missing-board"],
    ["--missing-board", "--platform", "granicus"],
    ["--missing-board", "--platform", PLATFORM, "--known-sources"],
    ["--known-sources", "--limit", "5"],
])
def test_a_board_run_takes_only_its_own_list(argv):
    with pytest.raises(SystemExit):
        asyncio.run(run_mod.run(run_mod.build_parser().parse_args(argv), None))
