"""GDELT GKG loader (#1672) on a small recorded fixture: no network, no database."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from ingestion.news import gdelt_gkg as g

FIXTURE = Path(__file__).parent / "fixtures" / "news" / "gkg_sample.tsv"
SEED = g.default_seed_path()


@pytest.fixture(scope="module")
def patterns():
    return g.keyword_regex(g.load_topics(SEED))


def _cells(**over):
    cells = [""] * g.N_COLUMNS
    cells[0], cells[1], cells[3] = "rec-1", "20261204024500", "example.org"
    cells[4] = "https://example.org/news/story"
    cells[10] = "3#Houston, Texas, United States#US#USTX#TX201#29.7#-95.3#1380948#10"
    cells[26] = "<PAGE_TITLE>Plain title</PAGE_TITLE>"
    for k, v in over.items():
        cells[int(k[1:])] = v
    return cells


def test_fixture_has_27_columns_and_blanked_columns():
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 8
    for line in lines:
        cells = line.split("\t")
        assert len(cells) == 27
        for i in (5, 6, 7, 8, 9, 11, 12, 13, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25):
            assert cells[i] == ""
        assert "PAGE_AUTHORS" not in cells[26]


def test_row_parser_fields():
    row = g.parse_row(_cells(C26="<PAGE_PRECISEPUBTIMESTAMP>20261203115900</PAGE_PRECISEPUBTIMESTAMP>"
                             "<PAGE_TITLE>T</PAGE_TITLE>"))
    assert row.record_id == "rec-1" and row.source_name == "example.org"
    assert row.published_at == datetime(2026, 12, 3, 11, 59, tzinfo=UTC)
    assert row.seen_at == datetime(2026, 12, 4, 2, 45, tzinfo=UTC)
    assert row.places == [{"type": "3", "name": "Houston, Texas, United States", "adm1": "USTX",
                           "adm2": "TX201", "feature_id": "1380948"}]


def test_parser_skips_bad_rows():
    assert g.parse_row(["a"] * 26) is None
    assert g.parse_row(_cells(C4="ftp://example.org/x")) is None
    assert g.parse_row(_cells(C4="")) is None


def test_published_at_is_null_without_precise_timestamp():
    assert g.parse_row(_cells()).published_at is None


def test_title_entities_decoded():
    row = g.parse_row(_cells(C26="<PAGE_TITLE>Dogs &amp; Cats &#39;n&#39; &quot;Data&quot;</PAGE_TITLE>"))
    assert row.title == "Dogs & Cats 'n' \"Data\""


def test_only_us_places_and_orgs_deduplicated():
    places = g.parse_places("4#London, UK#UK#UKH9#1#51#0#-2601889#3;3#Dallas, Texas#US#USTX#TX113#32#-96#1380944#5;"
                            "3#Dallas, Texas#US#USTX#TX113#32#-96#1380944#99")
    assert [p["name"] for p in places] == ["Dallas, Texas"]
    assert g.parse_organizations("Google,10;Google,50;Public Utility Commission Of Texas,7") == [
        "Google", "Public Utility Commission Of Texas"]


def test_embed_urls_cleaned():
    field = "https://youtube.com/channel/UCabc&quot;https://youtu.be/dQw4w9WgXcQ\\;https://youtube.com/user/x"
    assert g.clean_embeds(field) == ["https://youtube.com/channel/UCabc", "https://youtu.be/dQw4w9WgXcQ",
                                     "https://youtube.com/user/x"]


def test_keep_rule_title_or_url_and_us_place(patterns):
    kept = g.keep(g.parse_row(_cells(C26="<PAGE_TITLE>Council debates a new data center</PAGE_TITLE>")), patterns)
    assert kept and "data-centers" in kept.query_ids
    by_url = g.keep(g.parse_row(_cells(C4="https://x.org/2026/ercot-asks-data-centers_to-disclose")), patterns)
    assert by_url and "data-centers" in by_url.query_ids


def test_keep_rule_likely_us_story(patterns):
    topical = "<PAGE_TITLE>Council debates a new data center</PAGE_TITLE>"
    # GDELT found no place at all: kept on an ordinary host, dropped on a foreign country domain
    assert g.keep(g.parse_row(_cells(C10="", C26=topical)), patterns)
    assert g.keep(g.parse_row(_cells(C4="https://kxyz.tv/news/story", C10="", C26=topical)), patterns)
    assert g.keep(g.parse_row(_cells(C4="https://example.com.au/news/story", C10="", C26=topical)), patterns) is None
    assert g.keep(g.parse_row(_cells(C4="https://example.co.uk/news/story", C10="", C26=topical)), patterns) is None
    # only foreign places named: dropped, even on a .com host
    assert g.keep(g.parse_row(_cells(C10="4#London#UK#UKH9#1#51#0#-2601889#3", C26=topical)), patterns) is None
    # a US place named: kept whatever the host
    assert g.keep(g.parse_row(_cells(C4="https://example.co.uk/news/story", C26=topical)), patterns)
    # off topic
    assert g.keep(g.parse_row(_cells()), patterns) is None


def test_foreign_host():
    assert g.foreign_host("https://www.katherinetimes.com.au/story/1")
    assert g.foreign_host("https://example.co.uk/x")
    assert not g.foreign_host("https://www.wicz.com/story/1")
    assert not g.foreign_host("https://city.us/x") and not g.foreign_host("https://kxyz.tv/x")


def test_keyword_matches_whole_words_only(patterns):
    assert g.keep(g.parse_row(_cells(C26="<PAGE_TITLE>Metadata centers of excellence</PAGE_TITLE>")), patterns) is None
    assert g.keep(g.parse_row(_cells(C26="<PAGE_TITLE>The sub-data centers plan</PAGE_TITLE>")), patterns)
    assert g.keep(g.parse_row(_cells(C26="<PAGE_TITLE>Whole datacenters plan</PAGE_TITLE>")), patterns) is None


def test_fixture_end_to_end(patterns):
    seen, kept = g.parse_text(FIXTURE.read_text(encoding="utf-8"), patterns)
    assert seen == 8
    dc = [k for k in kept if "data-centers" in k.query_ids]
    # wgac.com names no place at all and is kept; dbt reads the place from the title later
    assert {k.row.source_name for k in dc} == {"houstonpublicmedia.org", "wbaa.org", "kcentv.com", "wgac.com"}
    names = {k.row.source_name for k in kept}
    assert "katherinetimes.com.au" not in names  # names only foreign places
    assert "iheart.com" not in names  # off topic


def test_raw_has_exactly_the_named_keys(patterns):
    _, kept = g.parse_text(FIXTURE.read_text(encoding="utf-8"), patterns)
    with_place = next(k for k in kept if k.row.places)
    no_place = next(k for k in kept if not k.row.places)
    assert g.raw_for(no_place, "f.gkg.csv.zip")["places"] == []
    raw = g.raw_for(with_place, "20261204024500.gkg.csv.zip")
    assert tuple(raw) == g.RAW_KEYS
    assert set(raw) == {"gkg_record_id", "source_name", "gdelt_seen_at", "places", "organizations",
                        "topic_query_ids", "file_name"}
    assert set(raw["places"][0]) == {"type", "name", "adm1", "adm2", "feature_id"}


def test_file_name_stepping():
    newest = datetime(2026, 12, 4, 2, 45, tzinfo=UTC)
    assert g.last_file_names(newest, 3) == [
        "20261204021500.gkg.csv.zip", "20261204023000.gkg.csv.zip", "20261204024500.gkg.csv.zip"]
    since = datetime(2026, 12, 4, 2, 20, tzinfo=UTC)
    assert g.since_file_names(since, newest) == ["20261204023000.gkg.csv.zip", "20261204024500.gkg.csv.zip"]
    exact = datetime(2026, 12, 4, 2, 30, tzinfo=UTC)
    assert g.since_file_names(exact, newest)[0] == "20261204023000.gkg.csv.zip"
    assert g.newest_from_lastupdate(
        "1 a http://data.gdeltproject.org/gdeltv2/20261204024500.export.CSV.zip\n"
        "2 b http://data.gdeltproject.org/gdeltv2/20261204024500.gkg.csv.zip\n") == newest


class _Resp:
    status_code = 200

    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


class _Fetcher:
    def __init__(self, content):
        self.content = content

    def get(self, url):
        return _Resp(self.content)


def test_dry_run_makes_no_database_call(monkeypatch, patterns):
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.gkg.csv", FIXTURE.read_text(encoding="utf-8"))

    def boom(*a, **k):
        raise AssertionError("database touched")

    for fn in ("create_tables", "processed_files", "upsert_items", "upsert_links", "record_file", "connect"):
        monkeypatch.setattr(g.store, fn, boom)
    totals = g.run(["20261204024500.gkg.csv.zip"], fetcher=_Fetcher(buf.getvalue()), patterns=patterns,
                   conn=None, dry_run=True)
    assert totals["rows_seen"] == 8 and totals["rows_kept"] >= 3


def test_item_rows_and_links(patterns):
    _, kept = g.parse_text(FIXTURE.read_text(encoding="utf-8"), patterns)
    items, link_rows = g.item_rows(kept, "f.gkg.csv.zip")
    assert len(items) == len({i[0] for i in items})
    assert all(i[1] == "gdelt_gkg" and i[2] == "article" and i[8] is None for i in items)
    assert {r[4] for r in link_rows} <= set(__import__("ingestion.news.links", fromlist=["x"]).LINK_KINDS)


# --- found in review of #1680 ----------------------------------------------------------------------------------------

def _zip(text: str | None) -> bytes:
    """A zip holding ``text`` as its one member, or no member at all for None."""
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        if text is not None:
            zf.writestr("x.gkg.csv", text)
    return buf.getvalue()


class _StatusResp:
    def __init__(self, status_code, content=b""):
        self.status_code, self.content = status_code, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _MapFetcher:
    """Answers each file name from a dict and records what was asked."""

    def __init__(self, by_name):
        self.by_name, self.asked = by_name, []

    def get(self, url):
        name = url.rsplit("/", 1)[-1]
        self.asked.append(name)
        return self.by_name[name]


def test_title_with_a_unicode_line_separator_stays_one_row(patterns):
    title = "Council debates a new data center second line\x85third"
    line = "\t".join(_cells(C26=f"<PAGE_TITLE>{title}</PAGE_TITLE>"))
    seen, kept = g.parse_text(line + "\r\n\n", patterns)  # CRLF row end and a blank last line
    assert seen == 1 and len(kept) == 1
    assert kept[0].row.title == "Council debates a new data center second line third"


def test_fetch_file_statuses():
    f = _MapFetcher({"a": _StatusResp(404), "b": _StatusResp(403), "c": _StatusResp(429), "d": _StatusResp(200, b"z")})
    assert g.fetch_file(f, "a") is None
    for name in ("b", "c"):
        with pytest.raises(RuntimeError, match="stopping, not retrying"):
            g.fetch_file(f, name)
    assert g.fetch_file(f, "d") == b"z"
    with pytest.raises(RuntimeError, match="lastupdate.txt"):
        g.stop_if_blocked(_StatusResp(429), "lastupdate.txt")
    g.stop_if_blocked(_StatusResp(200), "lastupdate.txt")


def test_run_continues_past_an_unreadable_zip(patterns):
    f = _MapFetcher({
        "bad.zip": _StatusResp(200, b"not a zip"),
        "empty.zip": _StatusResp(200, _zip(None)),
        "good.zip": _StatusResp(200, _zip(FIXTURE.read_text(encoding="utf-8"))),
    })
    totals = g.run(["bad.zip", "empty.zip", "good.zip"], fetcher=f, patterns=patterns, dry_run=True)
    assert totals["unreadable"] == 2 and totals["files"] == 1 and totals["rows_seen"] == 8


def test_run_skips_landed_files_and_commits_after_the_file_log(monkeypatch, patterns):
    calls = []

    class Conn:
        def commit(self):
            calls.append(("commit",))

    monkeypatch.setattr(g.store, "create_tables", lambda conn: calls.append(("create",)))
    monkeypatch.setattr(g.store, "processed_files", lambda conn: {"old.zip"})
    monkeypatch.setattr(g.store, "upsert_items", lambda conn, rows: calls.append(("items", len(rows))))
    monkeypatch.setattr(g.store, "upsert_links", lambda conn, rows: calls.append(("links", len(list(rows)))))
    monkeypatch.setattr(g.store, "record_file", lambda conn, name, seen, kept: calls.append(("file", name, seen)))
    f = _MapFetcher({"new.zip": _StatusResp(200, _zip(FIXTURE.read_text(encoding="utf-8")))})
    totals = g.run(["old.zip", "new.zip"], fetcher=f, patterns=patterns, conn=Conn())
    assert f.asked == ["new.zip"]  # the landed file is not fetched again
    assert totals["skipped"] == 1 and totals["files"] == 1
    assert [c[0] for c in calls] == ["create", "items", "links", "file", "commit"]
    assert calls[3] == ("file", "new.zip", 8)


def test_an_unreadable_file_is_not_logged_as_landed(monkeypatch, patterns):
    logged = []

    class Conn:
        def commit(self):
            pass

    monkeypatch.setattr(g.store, "create_tables", lambda conn: None)
    monkeypatch.setattr(g.store, "processed_files", lambda conn: set())
    monkeypatch.setattr(g.store, "record_file", lambda conn, name, seen, kept: logged.append(name))
    g.run(["bad.zip"], fetcher=_MapFetcher({"bad.zip": _StatusResp(200, b"not a zip")}), patterns=patterns, conn=Conn())
    assert logged == []  # so a later run reads it again


def test_limit_files():
    names = ["a", "b", "c", "d"]
    assert g.limit_files(names, 0, from_start=True) == names
    assert g.limit_files(names, 2, from_start=True) == ["a", "b"]  # --since resumes from the oldest
    assert g.limit_files(names, 2, from_start=False) == ["c", "d"]  # --last keeps the newest


def test_since_with_seconds_rounds_up_to_the_next_file():
    newest = datetime(2026, 12, 4, 2, 45, tzinfo=UTC)
    since = datetime(2026, 12, 4, 2, 30, 30, tzinfo=UTC)
    assert g.since_file_names(since, newest) == ["20261204024500.gkg.csv.zip"]


def test_vanity_two_letter_hosts_are_not_foreign():
    assert not g.foreign_host("https://news.la/story") and not g.foreign_host("https://kxyz.fm/story")
    assert g.foreign_host("https://example.de/story")


def test_upsert_keeps_a_stored_title_when_the_new_row_has_none():
    assert "COALESCE(EXCLUDED.title, bronze.bronze_news_item.title)" in g.store.UPSERT_ITEM_SQL


# --- dropped connections (#1684) -------------------------------------------------------------------------------------

class _FlakyFetcher:
    """Raises a dropped-connection error for the first ``drops`` calls, then answers."""

    def __init__(self, drops, resp):
        self.drops, self.resp, self.calls = drops, resp, 0

    def get(self, url):
        import httpx

        self.calls += 1
        if self.calls <= self.drops:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return self.resp


def test_a_dropped_connection_is_tried_once_more():
    pauses = []
    f = _FlakyFetcher(1, _StatusResp(200, b"z"))
    assert g.fetch_file(f, "a.zip", pause=10.0, sleep=pauses.append) == b"z"
    assert f.calls == 2 and pauses == [10.0]


def test_two_drops_stop_the_run_without_a_third_try():
    pauses = []
    f = _FlakyFetcher(5, _StatusResp(200, b"z"))
    with pytest.raises(g.GdeltUnavailable, match="unreachable for a.zip after 2 tries"):
        g.fetch_file(f, "a.zip", sleep=pauses.append)
    assert f.calls == 2 and len(pauses) == 1


def test_a_refusal_is_never_retried():
    for status in (403, 429):
        f = _FlakyFetcher(0, _StatusResp(status))
        with pytest.raises(g.GdeltUnavailable, match="not retrying"):
            g.fetch_file(f, "a.zip", sleep=lambda s: pytest.fail("slept before a refusal"))
        assert f.calls == 1


def test_a_stopped_file_is_not_logged_and_earlier_files_stay(monkeypatch, patterns):
    logged, commits = [], []

    class Conn:
        def commit(self):
            commits.append(1)

    class Fetcher:
        def get(self, url):
            import httpx

            if url.endswith("first.zip"):
                return _StatusResp(200, _zip(FIXTURE.read_text(encoding="utf-8")))
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(g.store, "create_tables", lambda conn: None)
    monkeypatch.setattr(g.store, "processed_files", lambda conn: set())
    monkeypatch.setattr(g.store, "upsert_items", lambda conn, rows: None)
    monkeypatch.setattr(g.store, "upsert_links", lambda conn, rows: None)
    monkeypatch.setattr(g.store, "record_file", lambda conn, name, seen, kept: logged.append(name))
    monkeypatch.setattr(g.time, "sleep", lambda s: None)
    with pytest.raises(g.GdeltUnavailable):
        g.run(["first.zip", "second.zip"], fetcher=Fetcher(), patterns=patterns, conn=Conn())
    assert logged == ["first.zip"] and len(commits) == 1


def test_a_server_error_stops_cleanly_and_is_not_retried():
    f = _FlakyFetcher(0, _StatusResp(500))
    with pytest.raises(g.GdeltUnavailable, match="HTTP 500 for a.zip"):
        g.fetch_file(f, "a.zip", sleep=lambda s: pytest.fail("slept before a server error"))
    assert f.calls == 1


def test_robots_disallow_or_unreadable_stops_cleanly():
    class Refused:
        calls = 0

        def get(self, url):
            self.calls += 1
            raise PermissionError(f"robots.txt disallows {url}")

    f = Refused()
    with pytest.raises(g.GdeltUnavailable, match="robots.txt disallows"):
        g.fetch_file(f, "a.zip", sleep=lambda s: pytest.fail("slept after robots.txt said no"))
    assert f.calls == 1


def _main_with(monkeypatch, fetcher_get):
    """Run ``main --last 1 --dry-run`` with ``PoliteFetcher`` replaced by a fake whose ``get`` is ``fetcher_get``."""
    from ingestion.data_centers import community_events

    calls = []

    class Fake:
        def __init__(self, **kwargs):
            pass

        def get(self, url):
            calls.append(url)
            return fetcher_get(url)

    monkeypatch.setattr(community_events, "PoliteFetcher", Fake)
    monkeypatch.setattr(g.time, "sleep", lambda s: None)
    return g.main(["--last", "1", "--dry-run"]), calls


def test_main_exit_code_2_when_gdelt_drops_twice(monkeypatch):
    import httpx

    def drop(url):
        raise httpx.ReadTimeout("timed out")

    code, calls = _main_with(monkeypatch, drop)
    assert code == 2 and len(calls) == 2  # lastupdate.txt: one try and one retry, then stop


def test_main_exit_code_2_on_a_refusal_a_server_error_and_robots(monkeypatch):
    for status in (403, 429, 500, 404):
        code, calls = _main_with(monkeypatch, lambda url, s=status: _StatusResp(s))
        assert code == 2 and len(calls) == 1, status

    def refused(url):
        raise PermissionError("robots.txt disallows it")

    code, calls = _main_with(monkeypatch, refused)
    assert code == 2 and len(calls) == 1


def test_main_exit_code_0_and_retry_on_lastupdate(monkeypatch):
    import httpx

    listing = _StatusResp(200)
    listing.text = "1 a http://data.gdeltproject.org/gdeltv2/20261204024500.gkg.csv.zip\n"
    state = {"n": 0}

    def get(url):
        state["n"] += 1
        if state["n"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        if url.endswith("lastupdate.txt"):
            return listing
        return _StatusResp(200, _zip(FIXTURE.read_text(encoding="utf-8")))

    code, calls = _main_with(monkeypatch, get)
    assert code == 0 and len(calls) == 3  # lastupdate.txt twice (drop, then ok) and one file
