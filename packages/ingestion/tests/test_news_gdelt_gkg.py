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
