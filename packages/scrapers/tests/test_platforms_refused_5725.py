"""What the nightly read remembers and leaves alone (#5725): refused hosts, paused platforms, tables in use. No network."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from scrapers.platforms import doctext, refused
from scrapers.platforms import run as run_mod
from scrapers.platforms.discover import (
    DUE_PLATFORMS,
    PAUSED_PLATFORMS,
    PortalTarget,
    due_targets,
)
from scrapers.platforms.http import Blocked, PoliteClient
from scrapers.platforms.store import (
    CAPTION_COLS,
    CAPTION_TABLE,
    INDEXES,
    MEETING_COLS,
    MEETING_TABLE,
    PORTAL_COLS,
    PORTAL_TABLE,
    PlatformStore,
)

NOW = datetime(2026, 12, 31, 9, tzinfo=UTC)
CHALLENGE = b'<html><script src="/_Incapsula_Resource?x=1"></script></html>'


def test_a_refused_host_is_remembered_for_a_week(tmp_path):
    path = tmp_path / "deep" / refused.FILE_NAME
    assert refused.recent(path) == {}
    refused.note(path, {})
    assert not path.exists()
    refused.note(path, {"a.gov": "http_429"}, now=NOW - timedelta(days=6))
    refused.note(path, {"b.gov": 403}, now=NOW)
    assert refused.recent(path, now=NOW) == {"a.gov": "http_429", "b.gov": "403"}
    assert refused.recent(path, now=NOW + timedelta(days=2)) == {"b.gov": "403"}
    refused.note(path, {"a.gov": "incapsula"}, now=NOW)  # it refused again: the week starts over
    assert set(refused.recent(path, now=NOW + timedelta(days=2))) == {"a.gov", "b.gov"}


class _Store:
    _conn = type("Conn", (), {"cursor": lambda self: object()})()


def _night(monkeypatch, tmp_path, answer) -> tuple[dict, list[str]]:
    targets = [PortalTarget("boardbook", f"meetings.boardbook.org/{n}", "a_1", "TX",
                            url=f"https://meetings.boardbook.org/Public/Organization/{n}") for n in (1, 2, 3)]
    targets.append(PortalTarget("iqm2", "town.iqm2.com", "b_1", "MA", url="https://town.iqm2.com/Citizens"))
    monkeypatch.setattr(run_mod, "due_targets", lambda cur, platforms=None, state_code=None: list(targets))
    monkeypatch.setattr(run_mod, "one_host_refused", lambda cur: [])
    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(req.url.host)
        return answer(req)

    monkeypatch.setattr(run_mod, "PoliteClient", lambda **kw: PoliteClient(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0, use_vpn_bypass=False))
    args = run_mod.build_parser().parse_args(["--due", "--report-dir", str(tmp_path)])
    return asyncio.run(run_mod.run(args, _Store())), asked


def test_one_bot_check_stops_every_portal_of_the_host_and_the_next_night_too(monkeypatch, tmp_path):
    def answer(req):
        if req.url.host == "meetings.boardbook.org":
            return httpx.Response(200, content=CHALLENGE, headers={"content-type": "text/html"})
        return httpx.Response(200, text="<html></html>")

    first, asked = _night(monkeypatch, tmp_path, answer)
    assert asked.count("meetings.boardbook.org") == 1 and first["due"]["portals_asked"] == 2
    assert first["hosts_stopped"] == {"meetings.boardbook.org": "incapsula"}
    assert first["due"]["platforms_stopped"] == ["boardbook"] and first["due"]["platforms_waiting"] == []

    second, asked = _night(monkeypatch, tmp_path, answer)
    assert "meetings.boardbook.org" not in asked and asked.count("town.iqm2.com") >= 1
    assert second["due"]["portals_due"] == 1 and second["hosts_stopped"] == {}
    assert second["due"]["platforms_waiting"] == ["boardbook"] and second["due"]["portals_waiting"] == 3


def test_a_read_that_is_stopped_halfway_still_remembers_the_refusal(tmp_path):
    async def go():
        async with run_mod.remembering_client(0, tmp_path / "r.json", {"old.gov": "http_403"}) as http:
            assert http.stopped_hosts == {"old.gov": "http_403"}
            http.stopped_hosts["new.gov"] = "http_429"
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        asyncio.run(go())
    assert refused.recent(tmp_path / "r.json") == {"new.gov": "http_429"}


def test_a_portal_waits_when_its_reads_or_its_own_pages_refused_us():
    legistar = PortalTarget("legistar", "dakota", None, "MN", url="https://dakota.legistar.com/Calendar.aspx")
    assert run_mod.left_alone(legistar, {"webapi.legistar.com"}) and run_mod.left_alone(legistar, {"dakota.legistar.com"})
    assert run_mod.left_alone(PortalTarget("iqm2", "www.x.gov", None, "MA", url="https://www.x.gov/c"), {"x.gov"})
    assert not run_mod.left_alone(legistar, {"other.legistar.com"})


def test_a_paused_platform_is_never_listed_even_by_name():
    assert "eboard" in PAUSED_PLATFORMS and set(PAUSED_PLATFORMS) <= set(DUE_PLATFORMS)
    assert due_targets(object(), platforms=["eboard"]) == []  # the warehouse isn't asked

    class Cur:
        params: dict = {}  # noqa: RUF012

        def execute(self, sql, params=None):
            self.params = params if "platforms" in (params or {}) else self.params

        def fetchall(self):
            return []

    cur = Cur()
    due_targets(cur)
    assert set(cur.params["platforms"]) == set(DUE_PLATFORMS) - set(PAUSED_PLATFORMS)
    doctext.select_docs(cur, platforms=(), doc_types=["agenda"], skip_done=True)
    assert cur.params["paused"] == list(PAUSED_PLATFORMS)
    assert "m.platform <> ALL(%(paused)s)" in doctext.build_select_sql()


class _Resp:
    def __init__(self, status: int, body: bytes, ctype: str = "text/html") -> None:
        self.status_code, self.content, self.headers = status, body, {"content-type": ctype}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(str(self.status_code))


@pytest.mark.parametrize(("resp", "stops"), [
    (_Resp(200, CHALLENGE), True),
    (_Resp(503, CHALLENGE), True),
    (_Resp(200, b"<html><p>Agenda</p></html>"), False),
    (_Resp(200, b"%PDF _incapsula_resource", "application/pdf"), False),
])
def test_a_bot_check_page_stops_the_text_read_of_that_site(resp, stops):
    class Client:
        def get(self, url, **kw):
            return resp

    f = doctext.PoliteFetcher(Client(), min_interval=0, sleep=lambda s: None)
    assert (f.get("https://a.gov/1") is None) is stops
    assert f.stopped_hosts == ({"a.gov": "incapsula"} if stops else {})


def test_the_text_read_leaves_refused_sites_alone_and_adds_its_own(monkeypatch, tmp_path):
    rows = [("iqm2", "j_1", "1", "MA", url, doctext.url_sha256(url), "agenda", date(2026, 12, 30), None, None)
            for url in ("https://www.lately.gov/1", "https://portal.gov/1", "https://new.gov/1")]

    class Cur:
        out: list = []  # noqa: RUF012

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            self.out = [("portal.gov",)] if "status = 'blocked'" in sql else rows

        def fetchall(self):
            return self.out

        def fetchone(self):
            return (3,)

    class Conn(Cur):
        def cursor(self):
            return Cur()

        def close(self):
            pass

    asked: list[str] = []

    class Client(Cur):
        def __init__(self, **kw):
            pass

        def get(self, url, **kw):
            asked.append(url)
            return _Resp(429, b"")

    import psycopg2

    monkeypatch.setattr(psycopg2, "connect", lambda dsn: Conn())
    monkeypatch.setattr(doctext.httpx, "Client", Client)
    path = tmp_path / refused.FILE_NAME
    refused.note(path, {"lately.gov": "http_403"})
    doctext.run(dsn="x", platforms=(), min_interval=0, refused_file=path)
    assert asked == ["https://new.gov/1"]
    assert refused.recent(path) == {"lately.gov": "http_403", "new.gov": "429"}


def test_the_soonest_meetings_agendas_are_read_first():
    assert doctext.build_select_sql(upcoming_only=True).rstrip().endswith("ORDER BY k.meeting_date, k.platform")


class _Catalog:
    """A connection that answers the catalog questions and notes every other statement."""

    autocommit = True

    def __init__(self, columns: dict[str, set[str]], indexes: set[str], fails: bool = False) -> None:
        self.columns, self.indexes, self.fails = columns, indexes, fails
        self.other: list[str] = []
        self.ended: list[str] = []

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass

    def execute(self, sql, params=None):
        if "information_schema.columns" in sql:
            self.rows = [(c,) for c in params[2] if c in self.columns.get(f"{params[0]}.{params[1]}", ())]
        elif "pg_indexes" in sql:
            self.rows = [(1,)] if params[1] in self.indexes else []
        else:
            self.other.append(sql)
            if self.fails and "CREATE" in sql:
                raise RuntimeError("canceling statement due to lock timeout")

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def commit(self):
        self.ended.append("commit")

    def rollback(self):
        self.ended.append("rollback")


HELD = {MEETING_TABLE: {*MEETING_COLS, "first_seen_at"}, CAPTION_TABLE: set(CAPTION_COLS), PORTAL_TABLE: set(PORTAL_COLS)}


def _ensure(conn) -> bool:
    store = PlatformStore.__new__(PlatformStore)
    store._conn = conn
    return store.ensure_tables()


def test_no_ddl_runs_on_tables_that_are_whole():
    conn = _Catalog(HELD, set(INDEXES))
    assert _ensure(conn) is False
    assert conn.other == []  # no lock is asked for, so nothing can queue behind it


def test_a_missing_index_is_made_alone():
    conn = _Catalog(HELD, set(INDEXES) - {"bronze_platform_meeting_portal_idx"})
    assert _ensure(conn) is True
    assert "lock_timeout" in conn.other[0] and len(conn.other) == 2  # and no ALTER, which waits for every reader
    assert conn.other[1].endswith("bronze_platform_meeting_portal_idx ON bronze.bronze_platform_meeting (platform, portal)")


@pytest.mark.parametrize("columns", [
    {**HELD, MEETING_TABLE: HELD[MEETING_TABLE] - {"votes_json"}},
    {k: v for k, v in HELD.items() if k != PORTAL_TABLE},
])
def test_missing_parts_are_made_under_a_short_lock_timeout(columns):
    conn = _Catalog(columns, set(INDEXES))
    assert _ensure(conn) is True
    assert "lock_timeout" in conn.other[0] and "CREATE TABLE" in conn.other[1]
    assert conn.ended == ["commit"] and conn.autocommit is True


def test_ddl_that_cannot_get_its_lock_fails_and_leaves_the_connection_usable():
    conn = _Catalog({}, set(), fails=True)
    with pytest.raises(RuntimeError, match="lock timeout"):
        _ensure(conn)
    assert conn.ended == ["rollback"] and conn.autocommit is True


def test_every_primegov_portal_shares_one_turn_one_pause_and_one_stop(monkeypatch):
    waits: list[float] = []

    async def no_sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr("scrapers.platforms.http.asyncio.sleep", no_sleep)
    asked: list[str] = []

    def answer(req):
        asked.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429 if req.url.host == "b.primegov.com" else 200, json=[])

    async def go():
        client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
        async with PoliteClient(client, min_interval_s=0, use_vpn_bypass=False) as http:
            await http.get("https://a.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings")
            with pytest.raises(Blocked):
                await http.get("https://b.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings")
            with pytest.raises(Blocked):
                await http.get("https://c.primegov.com/api/v2/PublicPortal/ListUpcomingMeetings")

    asyncio.run(go())
    assert len(asked) == 4 and not [u for u in asked if u.startswith("https://c.")]
    assert len(waits) == 3 and min(waits) > 1.9  # the first request to the next portal waits too
