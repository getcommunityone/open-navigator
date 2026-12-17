"""#2110: the ballot-location finder, driven by a fake fetcher over HTML written for the test (no network)."""

from __future__ import annotations

import httpx
import pytest
from ingestion.ballot_locations.find import (
    Disallowed,
    HostBlocked,
    Link,
    Page,
    PoliteFetcher,
    allowed,
    find_candidates,
    is_government_host,
    link_score,
    page_score,
    parse_page,
    write_candidates,
)

HOME = "https://www.sos.test.gov/"
SITE = {
    "https://www.sos.test.gov/": """
        <html><head><style>.ballot-measure{}</style></head><body>
        <a href="/elections">Elections</a>
        <a href="/about">About the office</a>
        <a href="https://news.example.com/ballot-measures">Ballot measures coverage</a>
        <a href="/files/amendments.pdf">Amendments (PDF)</a>
        <a href="/login">Ballot measure login</a>
        <a href="mailto:x@sos.test.gov">Email</a>
        </body></html>""",
    "https://www.sos.test.gov/elections": """
        <a href="/elections/constitutional-amendments#top">Constitutional amendments</a>
        <a href="/elections/results">Election results</a>
        <a href="https://vote.sos.test.gov/sample-ballot">Sample ballot</a>""",
    "https://www.sos.test.gov/elections/constitutional-amendments": """
        <h1>Statewide ballot measures</h1>
        <p>Amendment 1 (2024): Test water fund.</p><p>Amendment 2 (2024): Test schools.</p>
        <p>Amendment 3 (2022): Test roads. These constitutional amendments go to voters.</p>""",
    "https://www.sos.test.gov/elections/results": "<p>Election results for 2024.</p>",
    "https://vote.sos.test.gov/sample-ballot": "<p>Sample ballot lookup. Proposition list.</p>",
    "https://www.sos.test.gov/about": "<p>About us.</p>",
}


class FakeFetch:
    def __init__(self, site: dict[str, str], blocked: set[str] = frozenset()) -> None:
        self.site = site
        self.blocked = blocked
        self.calls: list[str] = []

    def __call__(self, url: str) -> Page:
        self.calls.append(url)
        if any(b in url for b in self.blocked):
            raise HostBlocked("HTTP 429")
        html = self.site.get(url)
        return Page(url, 200 if html is not None else 404, html or "")


def test_ranks_the_amendments_page_first_and_stays_on_official_hosts() -> None:
    fetch = FakeFetch(SITE)
    got = find_candidates("state:TS", [HOME], fetch)
    assert got[0].url == "https://www.sos.test.gov/elections/constitutional-amendments"
    assert got[0].rank == 1 and got[0].scope == "state:TS"
    urls = [c.url for c in got]
    assert (
        "https://vote.sos.test.gov/sample-ballot" in urls
    )  # a subdomain of the seed host
    assert not any(
        "news.example.com" in u for u in fetch.calls
    )  # off the official host
    assert not any("login" in u for u in fetch.calls)
    # A ballot-worded PDF link is now read (#2110, PDF lists); this one isn't on the test site, so it is skipped.
    assert "https://www.sos.test.gov/files/amendments.pdf" in fetch.calls
    assert (
        "https://www.sos.test.gov/about" not in fetch.calls
    )  # no ballot words, not followed
    assert [c.rank for c in got] == list(range(1, len(got) + 1))


def test_respects_the_page_budget() -> None:
    fetch = FakeFetch(SITE)
    find_candidates("state:TS", [HOME], fetch, max_pages=2)
    assert len(fetch.calls) == 2 and fetch.calls[0] == HOME


def test_a_blocked_host_is_never_asked_again() -> None:
    fetch = FakeFetch(SITE, blocked={"www.sos.test.gov/elections"})
    got = find_candidates("state:TS", [HOME], fetch)
    # The 429 on /elections stops the whole host: nothing after it on www.sos.test.gov is fetched.
    after = fetch.calls[fetch.calls.index("https://www.sos.test.gov/elections") + 1 :]
    assert not any("www.sos.test.gov" in u for u in after)
    assert all("constitutional" not in c.url for c in got)


def test_a_page_with_no_ballot_words_is_not_a_candidate() -> None:
    fetch = FakeFetch({HOME: "<p>Welcome.</p>"})
    assert find_candidates("state:TS", [HOME], fetch) == []


def test_parse_page_drops_scripts_fragments_and_mail_links() -> None:
    links, text = parse_page(
        "https://x.test.gov/a/",
        '<script>var ballot = 1;</script><a href="b#c">Ballot  measures</a><a href="mailto:a@b">m</a>',
    )
    assert links == [Link("https://x.test.gov/a/b", "Ballot measures")]
    assert "var ballot" not in text


def test_scores() -> None:
    assert link_score(
        Link("https://x.gov/elections/ballot-measures", "Ballot measures")
    ) > link_score(Link("https://x.gov/elections", "Elections"))
    assert link_score(Link("https://x.gov/about", "About")) == 0
    assert page_score(
        "Amendment 1 and Amendment 2 are constitutional amendments"
    ) > page_score("Election results")


@pytest.mark.parametrize(
    ("host", "gov"),
    [
        ("www.sos.alabama.gov", True),
        ("state.nj.us", True),
        ("co.test.ny.us", True),
        ("example.us", False),
        ("example.com", False),
    ],
)
def test_government_hosts(host: str, gov: bool) -> None:
    assert is_government_host(host) is gov


def test_allowed_only_on_seed_hosts() -> None:
    bases = ["sos.test.gov"]
    assert allowed("https://www.sos.test.gov/x", bases)
    assert allowed("https://vote.sos.test.gov/x", bases)
    assert not allowed("https://evilsos.test.gov/x", bases)
    assert not allowed("ftp://sos.test.gov/x", bases)


def test_write_candidates(tmp_path) -> None:
    got = find_candidates("county:TS:Test", [HOME], FakeFetch(SITE))
    path = write_candidates("county:TS:Test", got, tmp_path)
    assert path.name == "county_TS_Test.json" and path.read_text().startswith("[")


def _fetcher(
    routes: dict[str, httpx.Response], seen: list[httpx.Request]
) -> PoliteFetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return routes.get(str(request.url), httpx.Response(404))

    return PoliteFetcher(
        ["sos.test.gov", "example.com"],
        min_delay=0,
        transport=httpx.MockTransport(handler),
    )


def test_polite_fetcher_names_us_and_never_follows_a_redirect_off_the_official_hosts() -> (
    None
):
    seen: list[httpx.Request] = []
    f = _fetcher(
        {
            "https://www.sos.test.gov/elections": httpx.Response(
                302, headers={"location": "/elections/2024"}
            ),
            "https://www.sos.test.gov/elections/2024": httpx.Response(
                200,
                headers={"content-type": "text/html"},
                text="<p>Ballot measures</p>",
            ),
            "https://www.sos.test.gov/vendor": httpx.Response(
                302, headers={"location": "https://vendor.test.com/x"}
            ),
        },
        seen,
    )
    page = f("https://www.sos.test.gov/elections")
    assert page.status == 200 and page.url == "https://www.sos.test.gov/elections/2024"
    assert all("open-navigator" in r.headers["user-agent"] for r in seen)
    off = f("https://www.sos.test.gov/vendor")
    assert off.status == 0
    assert not any("vendor.test.com" in str(r.url) for r in seen)


def test_polite_fetcher_robots_and_blocks() -> None:
    seen: list[httpx.Request] = []
    f = _fetcher(
        {
            "https://example.com/robots.txt": httpx.Response(
                200, text="User-agent: *\nDisallow: /private\n"
            ),
            "https://www.sos.test.gov/robots.txt": httpx.Response(
                200, text="User-agent: *\nDisallow: /\n"
            ),
            "https://www.sos.test.gov/a": httpx.Response(
                200, headers={"content-type": "text/html"}, text="<p>x</p>"
            ),
            "https://www.sos.test.gov/busy": httpx.Response(429),
        },
        seen,
    )
    with pytest.raises(Disallowed):
        f(
            "https://example.com/private/page"
        )  # non-government host: robots obeyed, this URL only
    assert (
        f("https://www.sos.test.gov/a").status == 200
    )  # government host: Disallow not applied
    with pytest.raises(HostBlocked):
        f("https://www.sos.test.gov/busy")


def test_a_robots_403_blocks_the_host() -> None:
    f = _fetcher({"https://example.com/robots.txt": httpx.Response(403)}, [])
    with pytest.raises(HostBlocked):
        f("https://example.com/page")


def test_a_disallowed_url_is_skipped_but_the_host_is_kept() -> None:
    class Fetch(FakeFetch):
        def __call__(self, url: str) -> Page:
            if url.endswith("/elections"):
                self.calls.append(url)
                raise Disallowed(url)
            return super().__call__(url)

    site = dict(SITE)
    site[HOME] = (
        SITE[HOME]
        + '<a href="/elections/constitutional-amendments">Constitutional amendments</a>'
    )
    got = find_candidates("state:TS", [HOME], Fetch(site))
    assert got[0].url == "https://www.sos.test.gov/elections/constitutional-amendments"
