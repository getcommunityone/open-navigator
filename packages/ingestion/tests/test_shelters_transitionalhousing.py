"""ingestion.shelters.transitionalhousing: links, JSON-LD parse, pairing, privacy, crawl (#2288)."""

from __future__ import annotations

from datetime import UTC, datetime

from ingestion.shelters import transitionalhousing as t

HOME = """
<a href="https://www.transitionalhousing.org/state/alabama">Alabama</a>
<a href="https://www.transitionalhousing.org/state/new_york">NY</a>
<a href="/state/alabama">dup</a>
<a href="https://www.transitionalhousing.org/li/featured-one">Featured</a>
"""
STATE = """
<a href="https://www.transitionalhousing.org/ci/al-anniston">Anniston</a>
<a href="https://www.transitionalhousing.org/ci/al-_decatur">Decatur</a>
<a href="https://www.transitionalhousing.org/ci/ak-juneau">sidebar</a>
"""


def _ld(name, extra=""):
    return f"""<script type="application/ld+json">
    {{"@context": "http://schema.org", "@type": "LocalBusiness",
      "address": {{"@type":"PostalAddress","streetAddress":"106 East 22nd Street",
        "addressLocality":"Anniston","addressRegion":"AL","postalCode": "36201"}},
      "name": "{name}", "image": "https://x/g.jpg",
      "description": "Line one
 line two", "telephone":"(256) 362-2114"{extra}}}</script>"""


ORG = '<script type="application/ld+json">{"@type": "Organization", "contactPoint": [{"email":"support@transitionalhousing.org"}]}</script>'
CITY = (
    ORG
    + _ld("Anniston Fellowship", ',"email":"private@example.org"')
    + _ld("Second Home")
    + '<a href="https://www.transitionalhousing.org/li/anniston-fellowship">a</a>'
    '<a href="https://www.transitionalhousing.org/li/anniston-fellowship">dup</a>'
    '<a href="https://www.transitionalhousing.org/li/second-home">b</a>'
)


def test_links():
    assert t.extract_state_links(HOME) == ["alabama", "new_york"]
    assert t.extract_city_links(STATE, "al") == ["al-anniston", "al-_decatur"]
    assert t._state_code_of(t.extract_city_links(STATE)) == "al"


def test_parse_city_pairs_and_cleans():
    recs = t.parse_city(CITY, "al-anniston")
    assert [r["listing_slug"] for r in recs] == ["anniston-fellowship", "second-home"]
    r = recs[0]
    assert (r["name"], r["street"], r["city"], r["state"], r["zip"], r["phone"]) == (
        "Anniston Fellowship",
        "106 East 22nd Street",
        "Anniston",
        "AL",
        "36201",
        "(256) 362-2114",
    )
    assert r["description"] == "Line one\nline two"
    assert r["page_url"].endswith("/li/anniston-fellowship")


def test_no_email_kept():
    blob = str(t.parse_city(CITY, "al-anniston"))
    assert "@" not in blob


def test_mismatch_skips_city():
    assert (
        t.parse_city(
            ORG + _ld("Only") + '<a href="/li/a">a</a><a href="/li/b">b</a>', "x"
        )
        is None
    )
    assert (
        t.parse_city(ORG + '<script type="application/ld+json">{bad</script>', "x")
        is None
    )


def test_bronze_rows_last_wins():
    rows = t.bronze_rows(
        [
            {"listing_slug": "a", "page_url": "u", "n": 1},
            {"listing_slug": "a", "page_url": "u", "n": 2},
        ],
        seen_at=datetime(2026, 12, 23, tzinfo=UTC),
    )
    assert len(rows) == 1 and '"n": 2' in rows[0][1]


class FakeFetcher:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def get(self, url):
        self.calls.append(url)
        return self.pages.get(url)


def test_crawl_resumes_never_requests_li_and_skips_bad_city():
    base = t.BASE_URL
    pages = {
        base + "/state/alabama": STATE,
        base + "/ci/al-anniston": CITY,
        base + "/ci/al-_decatur": ORG + _ld("X"),  # 1 block, 0 links -> skipped
    }
    progress = t.load_progress(t.Path("/nonexistent"))
    landed = []
    f = FakeFetcher(pages)
    stats = t.crawl(
        f,
        progress,
        states=["alabama"],
        max_cities=0,
        land=landed.extend,
        save=lambda: None,
    )
    assert stats["listings"] == 2 and stats["skipped_cities"] == 1
    assert progress["cities_done"] == [
        "al-anniston"
    ]  # the skipped city is retried next run
    assert not any("/li/" in u for u in f.calls)
    f2 = FakeFetcher(pages)
    t.crawl(
        f2,
        progress,
        states=["alabama"],
        max_cities=0,
        land=landed.extend,
        save=lambda: None,
    )
    assert f2.calls == [base + "/ci/al-_decatur"]  # anniston not refetched
