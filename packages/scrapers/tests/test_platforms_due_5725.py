"""The reader's ``--due`` night (#5725): when it stops, what it writes and what it counts. No network, no database."""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta

import httpx
import pytest
from scrapers.platforms import (
    boardbook,
    due,
    eboard,
    granicus,
    legistar,
    municode,
    powerdms,
    public_portals,
)
from scrapers.platforms import run as run_mod
from scrapers.platforms.discover import (
    DUE_PLATFORMS,
    SHARED_HOST_PLATFORMS,
    PortalTarget,
)
from scrapers.platforms.http import PoliteClient, pace_key
from scrapers.platforms.model import PlatformMeeting, PortalResult
from scrapers.platforms.public_portals import BOARD_NOTE

CP = "civicplus_agenda_center"
#: One fixed day for the tests and the reader, so a run that crosses midnight passes too (#5971).
TODAY = date(2026, 6, 15)


class _Day(date):
    @classmethod
    def today(cls):
        return TODAY


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    for module in (due, run_mod):
        monkeypatch.setattr(module, "date", _Day)


def _target(portal: str, platform: str = "iqm2", held: str = "ok", **kw) -> PortalTarget:
    kw.setdefault("due_group", "quiet")
    return PortalTarget(platform, portal, "j1", "MA", url=f"https://{portal}/", held_status=held, **kw)


class _Night:
    """``read_due`` with a reader that answers from a table of statuses."""

    def __init__(self, statuses=None):
        self.statuses = statuses or {}
        self.asked: list[str] = []
        self.written: list[tuple[str, str]] = []
        self.stopped_hosts: dict[str, str] = {}

    async def read(self, t: PortalTarget) -> PortalResult:
        self.asked.append(t.portal)
        status = self.statuses.get(t.portal, "ok")
        if status == "crash":
            raise ValueError("a page's own words")
        return PortalResult(t.platform, t.portal, t.url or "", t.jurisdiction_id, status=status)

    def write(self, res: PortalResult, _t: PortalTarget):
        self.written.append((res.portal, res.status))
        return 2, 1, 0

    def go(self, targets, **kw) -> due.DueRead:
        kw.setdefault("concurrency", 1)
        return asyncio.run(due.read_due(
            targets, read_one=self.read, write_one=self.write, host_of=run_mod.target_host,
            stopped_hosts=self.stopped_hosts, refusals_in_a_row=run_mod.STOP_AFTER_REFUSALS,
            refusals_in_all=run_mod.STOP_AFTER_REFUSALS_IN_ALL, **kw,
        ))


def test_the_platforms_read_are_the_ones_with_a_reader_that_reads_something():
    assert set(DUE_PLATFORMS) == run_mod.READABLE_PLATFORMS - {"cablecast"}


def test_five_refusals_in_a_row_stop_that_platform_only():
    refusing = [f"no{i}.gov" for i in range(8)]
    night = _Night({p: "blocked" for p in refusing})
    targets = [_target(p, CP) for p in refusing] + [_target("iqm.gov", "iqm2"), _target("yes.gov", CP)]

    out = night.go(targets)

    assert night.asked == [*refusing[:5], "iqm.gov"]
    assert out.platforms_stopped == [CP]
    assert [s for _, s in night.written] == ["blocked"] * 5 + ["ok"]  # the ones not asked are not written


def test_ten_refusals_in_all_stop_the_platform():
    names = [f"{kind}{i}.gov" for i in range(14) for kind in ("no", "yes")]
    night = _Night({p: "blocked" for p in names if p.startswith("no")})

    night.go([_target(p) for p in names])

    assert night.asked == names[:19]


def test_a_shared_host_that_refused_is_not_asked_for_its_other_portals():
    night = _Night({"alpha": "blocked"})
    targets = [PortalTarget("legistar", c, "j1", "MA", held_status="ok") for c in ("alpha", "beta", "gamma")]

    out = night.go(targets)

    assert night.asked == ["alpha"] and night.written == [("alpha", "blocked")]
    assert out.platforms_stopped == ["legistar"]  # one refusal, and the whole platform is off


def test_a_host_the_client_stopped_is_not_asked_or_written():
    night = _Night()
    night.stopped_hosts["a.gov"] = "http_429"

    night.go([_target("a.gov"), _target("b.gov")])

    assert night.asked == ["b.gov"] and night.written == [("b.gov", "ok")]


def test_a_refusal_under_one_name_is_not_tried_under_the_other():
    night = _Night({"x.gov": "blocked"})

    night.go([_target("x.gov", CP), _target("other.gov"), _target("www.x.gov", CP)], concurrency=8)

    assert sorted(night.asked) == ["other.gov", "x.gov"]


@pytest.mark.parametrize("platform,names,most_open", [
    ("iqm2", ["x.gov", "www.x.gov"], 1),  # one server, one worker
    (CP, [f"c{i}.gov" for i in range(12)], due.PLATFORM_AT_ONCE[CP]),
    ("iqm2", [f"i{i}.gov" for i in range(12)], 8),
])
def test_how_many_portals_are_read_at_once(platform, names, most_open):
    open_now, most = [0], [0]
    night = _Night()

    async def slow(t):
        open_now[0] += 1
        most[0] = max(most[0], open_now[0])
        await asyncio.sleep(0.01)
        open_now[0] -= 1
        return PortalResult(t.platform, t.portal, "", "j1")

    night.read = slow
    out = night.go([_target(p, platform) for p in names], concurrency=8)

    assert most[0] == most_open and len(out.results) == len(names)


def test_civicplus_waiting_for_its_turn_does_not_hold_up_other_platforms():
    order: list[str] = []
    night = _Night()

    async def read(t):
        await asyncio.sleep(0.02 if t.platform == CP else 0)
        order.append(t.portal)
        return PortalResult(t.platform, t.portal, "", "j1")

    night.read = read
    night.go([_target(f"c{i}.gov", CP) for i in range(8)] + [_target("i.gov")], concurrency=8)

    assert order[0] == "i.gov" and len(order) == 9


def test_no_new_portal_is_started_after_max_minutes():
    now = [0.0]
    night = _Night()

    async def read(t):
        night.asked.append(t.portal)
        now[0] += 45  # seconds a portal
        return PortalResult(t.platform, t.portal, "", "j1")

    night.read = read
    out = night.go([_target(f"p{i}.gov") for i in range(6)], max_minutes=2, clock=lambda: now[0])

    assert night.asked == ["p0.gov", "p1.gov", "p2.gov"]  # started at 0, 45 and 90 seconds; the third finishes
    assert out.out_of_time and len(night.written) == 3


def test_a_failure_is_written_once_another_portal_answers():
    night = _Night({"a.gov": "error", "c.gov": "error"})

    out = night.go([_target("a.gov"), _target("b.gov"), _target("c.gov")])

    assert night.written == [("a.gov", "error"), ("b.gov", "ok"), ("c.gov", "error")]
    assert not out.network_down


def test_a_network_that_is_down_writes_nothing_and_stops():
    names = [f"d{i}.gov" for i in range(due.STOP_AFTER_ERRORS + 10)]
    night = _Night({p: "error" for p in names})

    out = night.go([_target(p) for p in names])

    assert out.network_down and night.written == []
    assert len(night.asked) == due.STOP_AFTER_ERRORS


def test_portals_that_failed_before_are_written_and_never_stop_the_run():
    names = [f"d{i}.gov" for i in range(due.STOP_AFTER_ERRORS + 10)]
    night = _Night({p: "error" for p in names})

    out = night.go([_target(p, held="error") for p in names])

    assert not out.network_down and len(night.written) == len(names)


def test_a_page_the_reader_cannot_take_does_not_end_the_night():
    night = _Night({"a.gov": "crash"})

    out = night.go([_target("a.gov"), _target("b.gov")])

    assert out.crashed == 1 and night.written == [("b.gov", "ok")]


def test_rows_the_warehouse_refuses_do_not_end_the_night():
    night = _Night()

    def write(res, t):
        if res.portal == "a.gov":
            raise OverflowError
        return 1, 1, 1

    night.write = write
    out = night.go([_target("a.gov"), _target("b.gov")], rejected=(OverflowError,))

    assert (out.not_written, out.new_meetings) == (1, 1)


def test_the_summary_and_its_line():
    listed = [_target(f"p{i}.gov", due_group="week" if i < 2 else "quiet") for i in range(5)]
    meeting = PlatformMeeting("iqm2", "1", "p0.gov", meeting_date=TODAY + timedelta(days=2))
    night = due.DueRead(
        results=[PortalResult("iqm2", "p0.gov", "", "j1", meetings=[meeting]),
                 PortalResult("iqm2", "p1.gov", "", "j1", status="blocked"),
                 PortalResult("iqm2", "p2.gov", "", "j1", status="error")],
        new_meetings=3, new_agenda_links=2, new_minutes_links=1,
    )

    summary = due.due_summary(night, listed=listed, applied=True, seconds=120)

    assert {k: summary[k] for k in ("portals_due", "portals_asked", "portals_read", "refused", "errors",
                                    "portals_left", "meetings_new", "agenda_links_new", "minutes_links_new",
                                    "upcoming_meetings_read")} == {
        "portals_due": 5, "portals_asked": 3, "portals_read": 1, "refused": 1, "errors": 1, "portals_left": 2,
        "meetings_new": 3, "agenda_links_new": 2, "minutes_links_new": 1, "upcoming_meetings_read": 1}
    assert summary["due_by_group"] == {"week": 2, "active": 0, "quiet": 3, "not_set_up": 0, "refused": 0}
    assert summary["by_platform"]["iqm2"]["due"] == 5 and summary["by_platform"]["iqm2"]["asked"] == 3
    line = due.due_line(summary)
    assert "3 of 5 asked (1 read, 1 refused, 1 errors), 2 left" in line and "2 new agenda links" in line
    dry = due.due_summary(night, listed=listed, applied=False, seconds=1)
    assert dry["meetings_new"] is None and "dry run, nothing written" in due.due_line(dry)


def test_a_sample_is_taken_from_the_whole_list():
    targets = [_target(f"p{i}.gov") for i in range(10)]
    assert [t.portal for t in due.spread(targets, 5)] == [f"p{i}.gov" for i in (0, 2, 4, 6, 8)]
    assert due.spread(targets, 0) == due.spread(targets, 20) == targets


@pytest.mark.parametrize("held,read,kept", [
    ("9 meetings, 9 with a board", "2 meetings, 2 with a board", True),
    ("9 meetings, 9 with a board", "0 meetings", True),
    ("9 meetings", "2 meetings, 2 with a board", False),  # older files may have no board yet
    (None, "2 meetings, 2 with a board", False),
])
def test_a_short_read_does_not_say_the_board_names_are_read(held, read, kept):
    result = PortalResult(CP, "a.gov", "", "j1", detail=read)
    due.keep_board_note(result, _target("a.gov", CP, held_detail=held))
    assert (BOARD_NOTE in result.detail) is kept


# --------------------------------------------------------------------------------
# run.py
# --------------------------------------------------------------------------------


class _Store:
    def __init__(self):
        self.written: list[tuple] = []
        self.rows: dict[str, tuple[bool, bool]] = {}  # meeting uid -> (has agenda, has minutes)
        self._conn = type("Conn", (), {"cursor": lambda self: object()})()

    def held_counts(self, platform, uids):
        held = [self.rows[u] for u in uids if u in self.rows]
        return len(held), sum(a for a, _ in held), sum(m for _, m in held)

    def write_portal(self, result, *, keep=(), fill=(), never_blank=False):
        self.written.append((result, keep, fill, never_blank))
        for m in result.meetings:
            self.rows[m.meeting_uid] = (bool(m.agenda_url), bool(m.minutes_url))


PAGE = '<a href="/AgendaCenter/ViewFile/Agenda/_{recent}-2">Agenda</a><a href="/AgendaCenter/ViewFile/Agenda/_{ahead}-3">Agenda</a><a href="/AgendaCenter/ViewFile/Agenda/_{old}-1">Agenda</a>'.format(
    recent=(TODAY - timedelta(days=44)).strftime("%m%d%Y"), ahead=(TODAY + timedelta(days=90)).strftime("%m%d%Y"),
    old=(TODAY - timedelta(days=46)).strftime("%m%d%Y"))


def _run(monkeypatch, tmp_path, hosts, *extra):
    targets = [PortalTarget(CP, h, "a_1", "MA", url=f"https://{h}/AgendaCenter", due_group="week", held_status="ok")
               for h in hosts]
    monkeypatch.setattr(run_mod, "due_targets", lambda cur, platforms=None, state_code=None: list(targets))
    monkeypatch.setattr(run_mod, "one_host_refused", lambda cur: [])

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(200, text=PAGE)

    monkeypatch.setattr(run_mod, "PoliteClient", lambda **kw: PoliteClient(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0, use_vpn_bypass=False))
    args = run_mod.build_parser().parse_args(["--due", "--report-dir", str(tmp_path), *extra])
    store = _Store()
    return asyncio.run(run_mod.run(args, store)), store


def test_a_due_run_reads_45_days_back_and_ahead_only_adds_and_counts(monkeypatch, tmp_path):
    summary_file = tmp_path / "s" / "last.json"
    summary, store = _run(monkeypatch, tmp_path, ["a.gov", "b.gov", "c.gov"], "--apply", "--limit", "2",
                          "--summary-file", str(summary_file))

    assert summary["since"] == (TODAY - timedelta(days=due.SINCE_DAYS)).isoformat()
    assert sorted(m.meeting_uid for r, *_ in store.written for m in r.meetings) == [
        "a.gov:2", "a.gov:3", "b.gov:2", "b.gov:3"]
    assert [w[1:] for w in store.written] == [(run_mod.BOARD_KEEP, run_mod.BOARD_FILL, True)] * 2
    night = summary["due"]
    assert (night["portals_due"], night["portals_asked"], night["portals_left"]) == (3, 2, 1)
    assert (night["meetings_new"], night["agenda_links_new"], night["minutes_links_new"]) == (4, 4, 0)
    assert night["upcoming_meetings_read"] == 2
    assert json.loads(summary_file.read_text()) == night


def test_a_second_due_run_counts_nothing_new(monkeypatch, tmp_path):
    _, store = _run(monkeypatch, tmp_path, ["a.gov"], "--apply")
    again = run_mod.write_due(store, store.written[0][0], _target("a.gov", CP))
    assert again == (0, 0, 0)


def test_a_dry_due_run_writes_nothing_and_since_can_be_given(monkeypatch, tmp_path):
    summary, store = _run(monkeypatch, tmp_path, ["a.gov"], "--since", "2000-01-01")
    assert store.written == [] and summary["due"]["meetings_new"] is None
    assert summary["since"] == "2000-01-01" and summary["meetings_read"] == 3


def test_other_runs_still_read_from_2025(monkeypatch, tmp_path):
    args = run_mod.build_parser().parse_args(["--report-dir", str(tmp_path)])
    assert asyncio.run(run_mod.run(args, _Store()))["since"] == "2025-01-01"


@pytest.mark.parametrize("argv", [
    ["--due", "--known-sources"],
    ["--due", "--platform", CP, "--missing-board"],
    ["--due", "--legistar-client", "dakota"],
    ["--due", "--jurisdiction-id", "a_1"],
    ["--known-sources", "--max-minutes", "5"],
    ["--known-sources", "--sample", "5"],
    ["--known-sources", "--limit", "5"],
])
def test_due_takes_only_its_own_list(argv):
    with pytest.raises(SystemExit):
        asyncio.run(run_mod.run(run_mod.build_parser().parse_args(argv), None))


# --------------------------------------------------------------------------------
# A read "since" 45 days ago must still give the meetings that are coming.
# --------------------------------------------------------------------------------

AHEAD = TODAY + timedelta(days=30)
SINCE = TODAY - timedelta(days=due.SINCE_DAYS)


def _granicus_dates() -> list[date]:
    html = (f'<table><tr><td>Council</td><td>{AHEAD:%m/%d/%Y}</td>'
            '<td><a href="AgendaViewer.php?view_id=1&event_id=9">Agenda</a></td></tr></table>')

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=html)

    async def go():
        client = PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0,
                              use_vpn_bypass=False)
        return await granicus.read_portal(client, "a.granicus.com", since=SINCE)

    return [m.meeting_date for m in asyncio.run(go()).meetings]


def _boardbook_dates() -> list[date]:
    html = (f'<table id="PublicMeetingsTable"><tr><td><div>{AHEAD:%B %d, %Y} - Regular</div></td><td>'
            '<a href="/Public/Agenda/1?meeting=5">Agenda</a></td></tr></table>')
    return [m.meeting_date for m in boardbook.parse_meetings(html, org="1", since=SINCE)]


def _eboard_dates() -> list[date]:
    html = (f'<table><tr><td>{AHEAD:%m/%d/%Y}</td><td><a onclick="ViewMeeting(\'S1\', \'5\', \'1\')">Regular</a>'
            "</td></tr></table>")
    found = eboard.parse_meetings(html, sid="S1", since=SINCE)
    return [m.meeting_date for m in found]


@pytest.mark.parametrize("dates", [
    _granicus_dates,
    _boardbook_dates,
    lambda: [m.meeting_date for m in public_portals.meetings_from_civicclerk(
        [{"id": 1, "startDateTime": f"{AHEAD}T18:00:00Z"}], tenant="a", since=SINCE)],
    lambda: [m.meeting_date for m in public_portals.meetings_from_agenda_center(
        f'<a href="/AgendaCenter/ViewFile/Agenda/_{AHEAD:%m%d%Y}-1">A</a>', "https://a.gov/AgendaCenter",
        since=SINCE)],
    lambda: [m.meeting_date for m in public_portals.meetings_from_listing(
        f'<a href="/agenda/1">{AHEAD:%B %d, %Y}</a>', "https://a.gov/", platform="iqm2", since=SINCE)],
    lambda: [m.meeting_date for m in powerdms.meetings_from_documents(
        [{"id": "1", "name": f"Agenda {AHEAD:%B %d, %Y}"}], key="K", since=SINCE)],
    lambda: [m.meeting_date for m in municode.meetings_from_municode(
        f'<table><tr><td class="views-field-field-calendar-date"><span class="date-display-single" '
        f'content="{AHEAD}T18:00:00-05:00">x</span></td><td class="views-field-title">Council</td>'
        '<td class="views-field-view-node"><a href="/bc/1">View</a></td></tr></table>',
        "https://a-st.municodemeetings.com/", since=SINCE)],
], ids=["granicus", "boardbook", "civicclerk", "civicplus", "listing", "powerdms", "municode"])
def test_a_read_since_a_past_day_gives_coming_meetings(dates):
    assert dates() == [AHEAD]


def test_legistar_asks_for_coming_meetings():
    url = legistar.events_url("a", SINCE, until=TODAY + timedelta(days=60))
    assert f"ge%20datetime%27{SINCE}%27" in url and f"le%20datetime%27{TODAY + timedelta(days=60)}%27" in url


def test_the_hosts_are_the_ones_the_client_stops_on():
    """``read_due`` skips a portal whose ``target_host`` the client stopped, so the two names must agree."""
    for t, url in [
        (PortalTarget("legistar", "dakota", None, None), legistar.events_url("dakota", SINCE)),
        (PortalTarget("civicclerk", "a.portal.civicclerk.com", None, None, url="https://a.portal.civicclerk.com/"),
         "https://a.api.civicclerk.com/v1/Events"),
        (PortalTarget("granicus", "a.granicus.com", None, None), granicus.view_publisher_url("a.granicus.com", 1)),
    ]:
        assert run_mod.target_host(t) == pace_key(url)


def test_the_shared_host_platforms_are_the_ones_whose_portals_share_a_host():
    portals = {
        "boardbook": "meetings.boardbook.org/{}", "eboard": "simbli.eboardsolutions.com/{}",
        "powerdms": "public.powerdms.com/{}", "legistar": "{}", "vimeo": "{}", "primegov": "{}.primegov.com",
    }
    shared = {
        p for p in DUE_PLATFORMS
        if len({run_mod.target_host(PortalTarget(p, portals.get(p, "{}.example.gov").format(n), None, None))
                for n in ("a", "b")}) == 1
    }
    assert shared == set(SHARED_HOST_PLATFORMS)
