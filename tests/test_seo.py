"""Sitemaps, per-route <head> meta and JSON-LD (#1430).

The live-story catalog is stubbed here (the stub never leaves the tests); the shapes match what ``api.seo._fetch_stories``
reads from ``civicsearch_topic`` / ``browse_transcript_count`` / ``topic_transcript_link``.
"""

from __future__ import annotations

import asyncio
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest

from api import seo, seo_detail
from api.main import app
from api.routes import seo as seo_routes

REPO = Path(__file__).resolve().parent.parent
INDEX_HTML = REPO / "web_app" / "index.html"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
BASE = "https://www.communityone.com"
PRIVATE = (
    "/dashboard",
    "/analytics",
    "/profile",
    "/settings",
    "/debate-grader",
    "/services",
    "/admin",
    "/feed-setup",
)

TOPIC_ROWS = [
    {
        "topic_id": 100001,
        "name": "Data centers",
        "query_id": "data-centers",
        "meetings": 2257,
    },
    {"topic_id": 100005, "name": "Guns", "query_id": "guns", "meetings": 7684},
    {
        "topic_id": 100006,
        "name": "Pickleball",
        "query_id": "pickleball",
        "meetings": 4014,
    },
]
STATE_ROWS = [
    {
        "topic_id": 100005,
        "state_code": "AL",
        "state": "Alabama",
        "meetings": 120,
        "last_meeting": date(2026, 11, 19),
    },
    {
        "topic_id": 100005,
        "state_code": "WY",
        "state": "Wyoming",
        "meetings": 3,
        "last_meeting": date(2026, 10, 2),
    },
    {
        "topic_id": 100001,
        "state_code": "VA",
        "state": "Virginia",
        "meetings": 300,
        "last_meeting": date(2026, 11, 23),
    },
    {
        "topic_id": 100006,
        "state_code": "TX",
        "state": "Texas",
        "meetings": 80,
        "last_meeting": date(2026, 11, 18),
    },
]


@pytest.fixture(autouse=True)
def no_warehouse(monkeypatch):
    """No test reaches a database: detail lookups fail fast (the default meta stays) and no detail sitemap is listed,
    unless a test stubs them."""

    async def down(*_a, **_k):
        raise ConnectionError("warehouse down")

    async def no_sections():
        return [], True

    async def no_officials():
        return None

    monkeypatch.setattr(seo_detail, "ensure_officials", no_officials)
    monkeypatch.setattr(seo_detail, "_officials_load", None)
    monkeypatch.setattr(seo_detail, "officials_loaded", lambda: True)
    monkeypatch.setattr(seo_detail, "_fetch_detail", down)
    monkeypatch.setattr(seo_detail, "sitemap_sections", no_sections)
    seo_detail._detail_cache.clear()
    seo_detail._sitemap_cache.clear()
    seo_detail._sitemap_locks.clear()
    seo_detail._detail_state.update(retry_at=0.0, fails=0)
    yield
    seo_detail._detail_cache.clear()
    seo_detail._sitemap_cache.clear()
    seo_detail._sitemap_locks.clear()
    seo_detail._detail_state.update(retry_at=0.0, fails=0)


@pytest.fixture
def stories(monkeypatch):
    shaped = seo.shape_stories(TOPIC_ROWS, STATE_ROWS)

    async def fake_fetch():
        return shaped

    monkeypatch.setattr(seo, "_fetch_stories", fake_fetch)
    seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)
    yield shaped
    seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)


def _get(path: str, headers: dict | None = None) -> httpx.Response:
    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get(path, headers=headers or {})

    return asyncio.run(go())


def _locs(xml_text: str, tag: str) -> list[str]:
    root = ET.fromstring(xml_text)
    return [el.findtext(f"{SM}loc") for el in root.findall(f"{SM}{tag}")]


# --- sitemaps -----------------------------------------------------------------------------------------------------


def test_sitemap_index_is_valid_xml_pointing_at_app_and_docs(stories):
    r = _get("/sitemap.xml")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/xml")
    root = ET.fromstring(r.text)
    assert root.tag == f"{SM}sitemapindex"
    assert _locs(r.text, "sitemap") == [
        f"{BASE}/sitemap-app.xml",
        f"{BASE}/docs/sitemap.xml",
    ]


def test_sitemap_app_lists_public_routes_and_live_stories(stories):
    r = _get("/sitemap-app.xml")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/xml")
    root = ET.fromstring(r.text)
    assert root.tag == f"{SM}urlset"
    locs = _locs(r.text, "url")
    assert len(locs) == len(set(locs)) and len(locs) < 50_000
    for expected in (
        f"{BASE}/",
        f"{BASE}/stories",
        f"{BASE}/stories/data-centers",
        f"{BASE}/stories/guns",
        f"{BASE}/stories/pickleball",
        f"{BASE}/browse-topics",
        f"{BASE}/browse-topics/all",
        f"{BASE}/browse-causes",
        f"{BASE}/data-explorer/map/us/2024/median_household_income",
        f"{BASE}/stories/guns/alabama",
        f"{BASE}/stories/data-centers/virginia",
    ):
        assert expected in locs, expected
    # A state below the meeting threshold stays out (thin page).
    assert f"{BASE}/stories/guns/wyoming" not in locs
    # #2216: the sitemap lists the path URLs, never the ?state= form.
    assert not any("?state=" in loc for loc in locs)
    for loc in locs:
        path = urlparse(loc).path
        assert not path.startswith("/api"), loc
        assert not any(path == p or path.startswith(p + "/") for p in PRIVATE), loc


def test_sitemap_lastmod_is_the_newest_meeting(stories):
    root = ET.fromstring(_get("/sitemap-app.xml").text)
    by_loc = {
        u.findtext(f"{SM}loc"): u.findtext(f"{SM}lastmod")
        for u in root.findall(f"{SM}url")
    }
    assert by_loc[f"{BASE}/stories/guns"] == "2026-11-19"
    assert by_loc[f"{BASE}/stories/guns/alabama"] == "2026-11-19"
    assert by_loc[f"{BASE}/stories/data-centers"] == "2026-11-23"
    for v in by_loc.values():
        assert v is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)


def test_sitemap_without_the_warehouse_keeps_the_registry_story_and_invents_nothing(
    monkeypatch,
):
    async def down():
        raise ConnectionError("warehouse down")

    monkeypatch.setattr(seo, "_fetch_stories", down)
    seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)
    try:
        locs = _locs(_get("/sitemap-app.xml").text, "url")
        assert f"{BASE}/stories/data-centers" in locs
        assert f"{BASE}/stories/guns" not in locs
        assert not any("?state=" in loc for loc in locs)
        # A story page still gets its hand-written title, and is not marked missing on a guess.
        meta = seo.route_meta("/stories/guns", {}, None)
        assert (
            meta.title == "Firearms — Data story | CommunityOne"
            and meta.robots == "index, follow"
        )
    finally:
        seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)


# --- per-route meta in the first HTML ----------------------------------------------------------------------------


class _Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.meta: dict[str, str] = {}
        self.canonical = None
        self.jsonld: list[str] = []
        self._in_title = False
        self._in_ld = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta" and ("name" in a or "property" in a):
            self.meta[a.get("name") or a.get("property")] = a.get("content", "")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
            self.jsonld.append("")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script":
            self._in_ld = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self.jsonld[-1] += data


def _head(html_text: str) -> _Head:
    h = _Head()
    h.feed(html_text)
    return h


@pytest.fixture
def built_index(monkeypatch):
    monkeypatch.setattr(seo_routes, "SPA_INDEX", INDEX_HTML)
    return INDEX_HTML


def test_story_page_html_has_its_own_title_and_description(stories, built_index):
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns"})
    assert r.status_code == 200
    assert "no-cache" in r.headers["cache-control"]
    h = _head(r.text)
    assert h.title == "Firearms — Data story | CommunityOne"
    assert h.meta["description"].startswith("Firearm rules")
    assert h.canonical == f"{BASE}/stories/guns"
    assert h.meta["og:title"] == h.title and h.meta["twitter:title"] == h.title
    assert h.meta["og:url"] == h.canonical and h.meta["og:type"] == "article"
    assert h.meta["og:description"] == h.meta["description"]
    home = _head(_get("/api/spa-shell", headers={"X-Original-URI": "/"}).text)
    assert home.title != h.title and home.meta["description"] != h.meta["description"]
    assert home.canonical == f"{BASE}/"


def test_state_story_page_names_the_state_and_keeps_only_state_in_canonical(
    stories, built_index
):
    h = _head(
        _get(
            "/api/spa-shell",
            headers={"X-Original-URI": "/stories/guns?state=AL&screen=overview"},
        ).text
    )
    assert h.title == "Firearms in Alabama — Data story | CommunityOne"
    # #2216: ?state=AL keeps working, and its canonical is the path URL.
    assert h.canonical == f"{BASE}/stories/guns/alabama"
    assert h.meta["description"].startswith("Alabama: ")


def test_core_pages_get_distinct_titles(stories, built_index):
    titles = {}
    for path in (
        "/",
        "/stories",
        "/browse-topics",
        "/browse-topics/all",
        "/browse-causes",
        "/search",
        "/stories/data-centers",
    ):
        titles[path] = _head(
            _get("/api/spa-shell", headers={"X-Original-URI": path}).text
        ).title
    assert len(set(titles.values())) == len(titles), titles


def test_private_pages_are_noindex_and_unknown_stories_are_not_indexed(
    stories, built_index
):
    assert (
        _head(_get("/api/spa-shell?uri=/settings").text)
        .meta["robots"]
        .startswith("noindex")
    )
    assert (
        _head(_get("/api/spa-shell?uri=/stories/no-such-topic").text)
        .meta["robots"]
        .startswith("noindex")
    )
    assert (
        _head(_get("/api/spa-shell?uri=/stories/guns").text).meta["robots"]
        == "index, follow"
    )


def test_render_escapes_markup_in_copy():
    meta = seo.RouteMeta(
        'A "quoted" <b>title</b>',
        "x & y",
        f"{BASE}/x",
        breadcrumbs=[seo.Breadcrumb("</script><b>", f"{BASE}/")],
    )
    out = seo.render_index(INDEX_HTML.read_text(encoding="utf-8"), meta)
    assert "<title>A &quot;quoted&quot; &lt;b&gt;title&lt;/b&gt;</title>" in out
    assert 'content="x &amp; y"' in out
    assert "</script><b>" not in out


# --- JSON-LD ------------------------------------------------------------------------------------------------------

REQUIRED = {
    "Organization": ("name", "url", "logo", "sameAs"),
    "WebSite": ("name", "url", "potentialAction"),
    "WebApplication": ("name", "url", "applicationCategory"),
    "ItemList": ("itemListElement", "numberOfItems"),
    "BreadcrumbList": ("itemListElement",),
}


def _check_node(node: dict) -> None:
    assert node.get("@context") == "https://schema.org"
    t = node.get("@type")
    assert t in REQUIRED, t
    for key in REQUIRED[t]:
        assert node.get(key), f"{t} is missing {key}"
    for key in ("url",):
        if key in node:
            assert node[key].startswith(BASE + "/"), node[key]
    if t in ("ItemList", "BreadcrumbList"):
        items = node["itemListElement"]
        assert [i["position"] for i in items] == list(range(1, len(items) + 1))
        for i in items:
            assert i["@type"] == "ListItem"
        if t == "ItemList":
            assert node["numberOfItems"] == len(items)
        else:
            for i in items:
                assert i["name"] and i["item"].startswith(BASE + "/")


def _site_jsonld() -> list[dict]:
    return [json.loads(b) for b in _head(INDEX_HTML.read_text(encoding="utf-8")).jsonld]


def test_homepage_jsonld_is_well_formed_and_current():
    nodes = _site_jsonld()
    for n in nodes:
        _check_node(n)
    by_type = {n["@type"]: n for n in nodes}
    org, site = by_type["Organization"], by_type["WebSite"]
    # One brand name everywhere: the Organization, the WebSite and the site config agree.
    assert org["name"] == site["name"] == seo.SITE_NAME == "CommunityOne"
    assert site["publisher"]["@id"] == org["@id"]
    # A search term no other "CommunityOne" holds (#2192): the brand plus the app name, on both nodes.
    for node in (org, site):
        assert node["alternateName"] == seo.SITE["alternateName"]
        assert "CommunityOne Navigator" in node["alternateName"]
        assert (
            "Open Navigator" in node["alternateName"]
        )  # the old name, so search links it to the new one (#2351)
        assert node["disambiguatingDescription"]
    # The logo is a raster file the app actually ships (the old .svg URL returned 404 on the live site).
    logo_path = urlparse(org["logo"]["url"]).path
    assert (
        logo_path.endswith(".png")
        and (REPO / "web_app" / "public" / logo_path.lstrip("/")).is_file()
    )
    assert org["sameAs"] == seo.ROUTES_DATA["sameAs"]
    assert all(u.startswith("https://") for u in org["sameAs"])
    template = site["potentialAction"]["target"]["urlTemplate"]
    assert (
        "{search_term_string}" in template
        and site["potentialAction"]["query-input"] == "required name=search_term_string"
    )
    # No stale or private page in the section list: each is a public sitemap route.
    sitemap_paths = {r["path"] for r in seo.ROUTES_DATA["routes"] if r.get("sitemap")}
    for item in by_type["ItemList"]["itemListElement"]:
        assert urlparse(item["item"]["url"]).path in sitemap_paths, item


def test_og_image_is_the_shipped_raster_logo():
    h = _head(INDEX_HTML.read_text(encoding="utf-8"))
    for key in ("og:image",):
        path = urlparse(h.meta[key]).path
        assert (REPO / "web_app" / "public" / path.lstrip("/")).is_file(), h.meta[key]
    assert h.meta["twitter:image"] == h.meta["og:image"]


def test_story_page_has_breadcrumb_jsonld(stories, built_index):
    h = _head(
        _get(
            "/api/spa-shell", headers={"X-Original-URI": "/stories/guns?state=AL"}
        ).text
    )
    crumbs = [json.loads(b) for b in h.jsonld if '"BreadcrumbList"' in b]
    assert len(crumbs) == 1
    _check_node(crumbs[0])
    assert [i["name"] for i in crumbs[0]["itemListElement"]] == [
        "CommunityOne",
        "Data stories",
        "Firearms",
        "Alabama",
    ]
    assert crumbs[0]["itemListElement"][-1]["item"] == f"{BASE}/stories/guns/alabama"
    # Every other JSON-LD block on the page still parses.
    for b in h.jsonld:
        _check_node(json.loads(b))


# --- review follow-ups (#1430) ------------------------------------------------------------------------------------


def test_state_without_meetings_is_noindex_with_the_story_as_canonical(
    stories, built_index
):
    h = _head(
        _get(
            "/api/spa-shell", headers={"X-Original-URI": "/stories/guns?state=GA"}
        ).text
    )
    assert h.title == "Firearms in Georgia — Data story | CommunityOne"
    assert h.meta["robots"] == "noindex, follow"
    assert h.canonical == f"{BASE}/stories/guns"
    # A code that isn't a state is ignored, not named in the title.
    zz = _head(
        _get(
            "/api/spa-shell", headers={"X-Original-URI": "/stories/guns?state=ZZ"}
        ).text
    )
    assert zz.title == "Firearms — Data story | CommunityOne"
    assert zz.canonical == f"{BASE}/stories/guns"


def test_state_path_url_matches_the_query_form(stories, built_index):
    # #2216: /stories/<slug>/<state-slug> has the same meta as ?state=XX, canonical to itself.
    path = _head(
        _get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns/alabama"}).text
    )
    query = _head(
        _get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns?state=AL"}).text
    )
    assert path.title == query.title == "Firearms in Alabama — Data story | CommunityOne"
    assert path.meta["description"] == query.meta["description"]
    assert path.canonical == query.canonical == f"{BASE}/stories/guns/alabama"
    assert path.meta["robots"] == "index, follow"


def test_state_slugs_round_trip_and_bad_slugs_are_not_pages(stories):
    assert seo.state_slug("NY") == "new-york"
    assert seo.state_slug("DC") == "district-of-columbia"
    assert all(seo.STATE_CODE_BY_SLUG[seo.state_slug(c)] == c for c in seo.STATE_NAMES)
    multi = seo.route_meta("/stories/guns/new-york", {}, stories)
    assert multi.title == "Firearms in New York — Data story | CommunityOne"
    # A state with no meetings for the story: noindex, canonical to the story (as with ?state=GA).
    assert multi.robots == "noindex, follow" and multi.canonical == f"{BASE}/stories/guns"
    bad = seo.route_meta("/stories/guns/atlantis", {}, stories)
    assert bad.title == "Firearms — Data story | CommunityOne"
    assert bad.robots == "noindex, follow" and bad.canonical == f"{BASE}/stories/guns"
    # An explicit ?state= wins over the path segment, as in the app (whose StoryRoute then moves it into the path).
    both = seo.route_meta("/stories/guns/alabama", {"state": ["VA"]}, stories)
    assert both.title == "Firearms in Virginia — Data story | CommunityOne"
    # A ?state= that isn't a state leaves the path's.
    junk = seo.route_meta("/stories/guns/alabama", {"state": ["ZZ"]}, stories)
    assert junk.title == "Firearms in Alabama — Data story | CommunityOne"


def test_state_names_come_from_the_shared_map(stories):
    # The warehouse's spelling is not used for the label: server and app read the same states.json.
    assert seo.STATE_NAMES["GA"] == "Georgia" and len(seo.STATE_NAMES) == 51
    meta = seo.route_meta("/stories/guns", {"state": ["al"]}, stories)
    assert meta.title == "Firearms in Alabama — Data story | CommunityOne"
    assert meta.robots == "index, follow"


def test_unknown_paths_are_noindex_and_detail_pages_stay_indexable():
    assert seo.route_meta("/no-such-page").robots == "noindex, follow"
    assert seo.route_meta("/decisions/123").robots == "index, follow"
    assert seo.route_meta("/organizations/abc").robots == "index, follow"


def test_private_check_decodes_the_path():
    assert seo.route_meta("/admi%6e").robots == "noindex, nofollow"
    assert seo.route_meta("/%73ettings").robots == "noindex, nofollow"


def test_browse_all_topics_title_matches_the_page():
    assert (
        seo.route_meta("/browse-topics/all").title == "Browse all topics | CommunityOne"
    )


def test_rendered_page_marks_which_page_it_was_rendered_for(stories, built_index):
    text = _get(
        "/api/spa-shell", headers={"X-Original-URI": "/stories/guns?state=AL"}
    ).text
    assert _head(text).meta["seo-rendered"] == "/stories/guns?state=AL"


def test_outage_serves_the_stale_list_and_backs_off(monkeypatch, stories):
    calls = {"n": 0}

    async def down():
        calls["n"] += 1
        raise ConnectionError("warehouse down")

    async def run():
        first = await seo.load_stories()  # fresh fetch from the `stories` fixture
        assert first is not None and "guns" in first
        monkeypatch.setattr(seo, "_fetch_stories", down)
        seo._stories_cache["at"] = -1e9  # the cached list is now stale
        again = await seo.load_stories()
        third = await seo.load_stories()
        return first, again, third

    first, again, third = asyncio.run(run())
    assert again is first and third is first  # the last good list keeps being served
    assert (
        calls["n"] == 1
    )  # the second call is inside the back-off and doesn't hit the warehouse


# --- Body text for crawlers (#1559) -------------------------------------------------------------------------------


class _Body(HTMLParser):
    """The text and links inside ``#root``."""

    def __init__(self):
        super().__init__()
        self.depth = 0
        self.h1 = ""
        self.p = ""
        self.links: list[tuple[str, str]] = []
        self._tag = None
        self._href = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div" and a.get("id") == "root":
            self.depth = 1
            return
        if not self.depth:
            return
        if tag == "div":
            self.depth += 1
        self._tag = tag
        if tag == "a":
            self._href = a.get("href")
            self.links.append((self._href, ""))

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            self.depth -= 1
        self._tag = None

    def handle_data(self, data):
        if not self.depth:
            return
        if self._tag == "h1":
            self.h1 += data
        elif self._tag == "p":
            self.p += data
        elif self._tag == "a":
            href, text = self.links[-1]
            self.links[-1] = (href, text + data)


def _body(html_text: str) -> _Body:
    b = _Body()
    b.feed(html_text)
    return b


def test_story_page_body_has_heading_lede_and_section_links(stories, built_index):
    b = _body(_get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns"}).text)
    assert b.h1 == "Firearms — Data story"
    assert b.p.startswith("Firearm rules")
    hrefs = dict(b.links)
    assert hrefs["/"] == "CommunityOne"
    assert hrefs["/stories"] == "All data stories"
    assert set(hrefs) - {"/"} == {p for p, _ in seo.section_links()}


def test_every_core_page_body_matches_its_head(stories, built_index):
    for path in ("/", "/stories", "/browse-topics", "/search", "/nonprofits"):
        text = _get("/api/spa-shell", headers={"X-Original-URI": path}).text
        h, b = _head(text), _body(text)
        expected = h.title if path == "/" else f"{b.h1} | CommunityOne"
        assert b.h1 and (
            b.h1 == seo.HOME_HEADING if path == "/" else expected == h.title
        ), (path, b.h1, h.title)
        assert b.p == h.meta["description"], path
    assert _body(_get("/api/spa-shell?uri=/").text).h1 == seo.HOME_HEADING


def test_private_page_body_has_no_section_links(stories, built_index):
    b = _body(_get("/api/spa-shell?uri=/settings").text)
    assert b.h1 and b.links == []


def test_body_escapes_markup():
    meta = seo.RouteMeta(
        "<script>alert(1)</script> | CommunityOne", "<img src=x onerror=1>", f"{BASE}/x"
    )
    out = seo.render_index(INDEX_HTML.read_text(encoding="utf-8"), meta)
    root = out[out.index('<div id="root">') :]
    assert "<script>alert" not in root and "<img src=x" not in root
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in root


def test_query_string_markup_never_reaches_the_body(stories, built_index):
    text = _get(
        "/api/spa-shell",
        headers={"X-Original-URI": "/stories/guns?state=%3Cscript%3Ex%3C/script%3E"},
    ).text
    assert "<script>x" not in text


def test_body_fills_a_root_div_with_whitespace():
    shell = '<html><head><title>x</title></head><body><div id="root">\n  </div></body></html>'
    out = seo.render_index(shell, seo.route_meta("/stories"))
    assert '<div id="root"><main data-seo-fallback><h1>All data stories</h1>' in out


def test_about_page_is_indexable_and_in_the_sitemap(stories):
    """#1605: the public ownership page Google asks for. Without a routes.json entry the server served /about
    ``noindex`` (the app's fallback), so search engines never saw it."""
    meta = seo.route_meta("/about")
    assert meta.robots == "index, follow"
    assert meta.canonical == f"{BASE}/about"
    assert "501(c)(3)" in meta.description
    assert f"{BASE}/about" in _locs(_get("/sitemap-app.xml").text, "url")


def test_home_title_and_heading_name_the_brand_and_the_app():
    """#2192, #2351: the home page's <title> and server-rendered <h1> carry "CommunityOne Navigator"."""
    assert seo.DEFAULT_TITLE.startswith("CommunityOne Navigator")
    assert len(seo.DEFAULT_TITLE) <= 60
    h = _head(INDEX_HTML.read_text(encoding="utf-8"))
    assert h.title == seo.DEFAULT_TITLE
    home = seo.RouteMeta(seo.DEFAULT_TITLE, seo.DEFAULT_DESCRIPTION, BASE + "/")
    assert home.heading == "CommunityOne Navigator"
    assert "<h1>CommunityOne Navigator</h1>" in seo.render_body(home)


# --- detail pages (#2206) -----------------------------------------------------------------------------------------

MEETING_ROW = {
    "event_meeting_id": 4242,
    "body_name": "Short Term Rental Working Group",
    "jurisdiction_name": "Nashville",
    "city": "Nashville",
    "state": "Tennessee",
    "state_code": "TN",
    "meeting_date": "2026-10-13",
    "meeting_summary": "The group reviewed **permit caps** for short-term rentals\nand heard from neighbors.",
    "agenda_summary": None,
    "headline_title": "Working group weighs a cap on STR permits",
    "headline_summary": None,
    "headline_decisions": None,
    "governing_body_id": "tn-nashville-str-wg",
    "decision_headlines": ["Recommend a 3% permit cap", "Hold a second hearing"],
    "is_public_meeting": True,
}


def test_meeting_title_names_body_place_and_date():
    m = seo_detail.meeting_meta(MEETING_ROW)
    assert (
        m.title
        == "Short Term Rental Working Group meeting — Nashville, TN · Oct 13, 2026 | CommunityOne"
    )
    assert (
        m.description
        == "The group reviewed permit caps for short-term rentals and heard from neighbors."
    )
    assert m.canonical == f"{BASE}/meetings/4242"
    assert m.robots == "index, follow"
    assert "Recommend a 3% permit cap" in m.body_html_extra
    assert 'href="/bodies/tn-nashville-str-wg"' in m.body_html_extra
    assert [c.url for c in m.breadcrumbs] == [
        f"{BASE}/",
        f"{BASE}/bodies/tn-nashville-str-wg",
        f"{BASE}/meetings/4242",
    ]


def test_meeting_with_missing_values_leaves_them_out_rather_than_invent_them():
    row = {
        "event_meeting_id": 7,
        "body_name": None,
        "jurisdiction_name": None,
        "state_code": None,
        "meeting_date": None,
    }
    m = seo_detail.meeting_meta(row)
    assert m.title == "Meeting | CommunityOne"
    assert m.description == "Meeting."
    assert "<h2>" not in m.body_html_extra


def test_student_event_meeting_is_noindex():
    m = seo_detail.meeting_meta({**MEETING_ROW, "is_public_meeting": False})
    assert m.robots == "noindex, follow"


def _jsonld_blocks(out: str, kind: str) -> list[dict]:
    pat = rf'<script type="application/ld\+json" data-seo="{kind}">(.*?)</script>'
    return [json.loads(m) for m in re.findall(pat, out, flags=re.DOTALL)]


def test_meeting_page_carries_an_event_jsonld_block_from_the_row():
    """#2217: the meeting's server HTML has a schema.org Event built only from warehouse values."""
    m = seo_detail.meeting_meta(MEETING_ROW)
    out = seo.render_index(INDEX_HTML.read_text(encoding="utf-8"), m)
    head = out[: out.index("</head>")]
    assert head.index('data-seo="breadcrumbs"') < head.index('data-seo="jsonld"')
    [event] = _jsonld_blocks(out, "jsonld")
    assert event == {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": "Short Term Rental Working Group meeting",
        "startDate": "2026-10-13",
        "url": f"{BASE}/meetings/4242",
        "location": {
            "@type": "Place",
            "name": "Nashville, Tennessee",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Nashville",
                "addressRegion": "TN",
                "addressCountry": "US",
            },
        },
        "organizer": {
            "@type": "GovernmentOrganization",
            "name": "Short Term Rental Working Group",
            "url": f"{BASE}/bodies/tn-nashville-str-wg",
        },
    }
    # No warehouse column says how people attended, so the mode is left out rather than guessed.
    assert "eventAttendanceMode" not in event


def test_meeting_event_jsonld_escapes_closing_tags():
    row = {**MEETING_ROW, "body_name": "Board</script><script>alert(1)</script>"}
    out = seo.render_index(INDEX_HTML.read_text(encoding="utf-8"), seo_detail.meeting_meta(row))
    block = re.search(r'data-seo="jsonld">(.*?)</script>', out, flags=re.DOTALL).group(1)
    assert "</" not in block and "<\\/script>" in block
    assert json.loads(block)["organizer"]["name"] == "Board</script><script>alert(1)</script>"


def test_meeting_event_jsonld_leaves_missing_values_out():
    row = {**MEETING_ROW, "body_name": None, "governing_body_id": None, "jurisdiction_name": None,
           "city": None, "state": None, "state_code": None}
    [event] = seo_detail.meeting_meta(row).jsonld
    assert event["name"] == "Public meeting"
    assert "organizer" not in event and "location" not in event
    # No date: an Event needs a startDate, so no block at all; nor for a student event.
    assert seo_detail.meeting_meta({**MEETING_ROW, "meeting_date": None}).jsonld == []
    assert seo_detail.meeting_meta({**MEETING_ROW, "is_public_meeting": False}).jsonld == []
    out = seo.render_index(
        INDEX_HTML.read_text(encoding="utf-8"), seo_detail.meeting_meta({**MEETING_ROW, "meeting_date": None})
    )
    assert 'data-seo="jsonld"' not in out


def test_meeting_without_summary_describes_its_decisions():
    m = seo_detail.meeting_meta({**MEETING_ROW, "meeting_summary": None})
    assert m.description.startswith(
        "Short Term Rental Working Group meeting, Nashville, TN decided: Recommend a 3%"
    )


def test_long_descriptions_are_clipped_at_a_word():
    long = "word " * 80
    m = seo_detail.meeting_meta({**MEETING_ROW, "meeting_summary": long})
    assert len(m.description) <= seo_detail.DESCRIPTION_MAX and m.description.endswith(
        "word…"
    )
    assert "<p>word word" in m.body_html_extra  # the whole summary is in the body text


def test_body_title_and_description_use_real_counts():
    row = {
        "governing_body_id": "al-tuscaloosa-council",
        "body_name": "City Council",
        "meeting_count": 212,
        "first_meeting_date": date(2019, 1, 8),
        "last_meeting_date": date(2026, 11, 24),
        "jurisdiction_name": "Tuscaloosa",
        "state_code": "AL",
        "state": "Alabama",
    }
    meetings = [
        {
            "meeting_title": "Regular meeting",
            "meeting_date": date(2026, 11, 24),
            "event_meeting_id": 9,
        }
    ]
    m = seo_detail.body_meta(row, meetings)
    assert m.title == "City Council — Tuscaloosa, Alabama | CommunityOne"
    assert m.description == (
        "Meetings, members and decisions of the City Council in Tuscaloosa, Alabama: "
        "212 meetings on record since Jan 2019, most recent Nov 24, 2026."
    )
    assert (
        'href="/meetings/9"' in m.body_html_extra
        and "Regular meeting, Nov 24, 2026" in m.body_html_extra
    )


def test_decision_and_bill_titles():
    d = seo_detail.decision_meta(
        {
            "event_decision_id": "abc 1",
            "headline": "Council caps short-term rental permits",
            "decision_statement": "Approved an ordinance capping permits at 3% of units.",
            "outcome": "approved",
            "jurisdiction_name": "Pasco",
            "state_code": "WA",
            "event_meeting_id": 5,
            "meeting_name": "City Council",
            "meeting_date": "2026-06-02",
        }
    )
    assert (
        d.title == "Council caps short-term rental permits — Pasco, WA | CommunityOne"
    )
    assert d.canonical == f"{BASE}/decisions/abc%201"
    assert d.description == "Approved an ordinance capping permits at 3% of units."
    assert (
        'href="/meetings/5"' in d.body_html_extra
        and "Outcome: approved" in d.body_html_extra
    )
    b = seo_detail.bill_meta(
        {
            "event_bill_id": "b1",
            "official_number": "Ord. 2026-14",
            "title": "Short-term rentals",
            "jurisdiction_name": "Pullman",
            "state_code": "WA",
            "meeting_name": "City Council",
            "meeting_date": "2026-07-01",
        }
    )
    assert b.title == "Ord. 2026-14: Short-term rentals — Pullman, WA | CommunityOne"
    assert (
        b.description
        == "Ord. 2026-14: Short-term rentals, discussed at the City Council in Pullman, WA on Jul 1, 2026."
    )


def test_detail_markup_is_escaped():
    m = seo_detail.meeting_meta(
        {**MEETING_ROW, "decision_headlines": ["<script>x</script>"]}
    )
    assert (
        "<script>x" not in m.body_html_extra and "&lt;script&gt;" in m.body_html_extra
    )


def test_parse_detail_only_takes_detail_paths():
    assert seo_detail.parse_detail("/meetings/4242") == ("meetings", "4242")
    assert seo_detail.parse_detail("/bodies/al-x") == ("bodies", "al-x")
    assert seo_detail.parse_detail("/meetings/abc") is None
    assert seo_detail.parse_detail("/meetings/1/extra") is None
    assert seo_detail.parse_detail("/person/1") is None


def test_bodies_are_indexable():
    assert seo.route_meta("/bodies/al-x").robots == "index, follow"


def test_detail_page_html_carries_the_record(monkeypatch, built_index):
    async def fetch(kind, rid, path):
        assert (kind, rid) == ("meetings", "4242")
        return seo_detail.meeting_meta(MEETING_ROW)

    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/meetings/4242"})
    h = _head(r.text)
    assert h.title.startswith("Short Term Rental Working Group meeting — Nashville, TN")
    assert h.meta["og:title"] == h.title and h.canonical == f"{BASE}/meetings/4242"
    b = _body(r.text)
    assert (
        b.h1 == "Short Term Rental Working Group meeting — Nashville, TN · Oct 13, 2026"
    )
    assert (
        dict(b.links)["/bodies/tn-nashville-str-wg"]
        == "Short Term Rental Working Group: all meetings"
    )


# --- the record's words go through the privacy filter (#5547); every name and address here is made up --------------

_FETCH_DETAIL = seo_detail._fetch_detail
_AREA = "northeast Springfield near Main St and I-20"
_SENTENCE = "The board deferred the patio permit for the home of Dana Quillfeather at 4127 Elmwood Drive for two weeks."
_HEADLINE = "Patio permit at 4127 Elmwood deferred two weeks"
_PLACE = {"jurisdiction_name": "Exampleton", "city": "Exampleton", "state": "Alabama", "state_code": "AL"}
_ROWS = {
    "meetings": {
        **MEETING_ROW,
        **_PLACE,
        "meeting_summary": f"{_SENTENCE} Alex Thistlewood voted yes.",
        "headline_title": "Dana Quillfeather asks for a patio permit",
        "decision_pairs": [[_HEADLINE, _SENTENCE, "d-1"]],
    },
    "decisions": {
        **_PLACE,
        "event_decision_id": "d-1",
        "headline": _HEADLINE,
        "decision_statement": _SENTENCE,
        "outcome": "deferred",
        "primary_theme": "Zoning and Land Use",
        "event_meeting_id": 4242,
        "meeting_name": "Board of Zoning Adjustment",
        "meeting_date": "2026-10-13",
        "is_public_meeting": True,
    },
    "bills": {
        **_PLACE,
        "event_bill_id": "b-1",
        "official_number": "2026-14",
        "title": "Special exception for a home at 4127 Elmwood Drive for Dana Quillfeather",
        "leg_type": "resolution",
        "status": "pending",
        "event_meeting_id": 4242,
        "meeting_name": "City Council",
        "meeting_date": "2026-10-13",
        "is_public_meeting": True,
    },
    "bodies": {
        **_PLACE,
        "governing_body_id": "al-x",
        "body_name": "Board of Zoning Adjustment",
        "meeting_count": 1,
        "first_meeting_date": "2026-10-13",
        "last_meeting_date": "2026-10-13",
    },
}


class _Conn:
    def __init__(self, row):
        self.row = row

    async def fetchrow(self, sql, *_a):
        return self.row

    async def fetch(self, sql, *_a):
        if "event_decision_home" in sql:
            return [{"event_decision_id": i, "area_name": _AREA, "is_called_home": True} for i in _a[0] if i == "d-1"]
        title = "Hearing on the home of Dana Quillfeather at 4127 Elmwood Drive"
        return [{"meeting_title": title, "meeting_date": "2026-10-13", "event_meeting_id": 4242}]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_a):
        return False


def _page(monkeypatch, kind: str, rid: str, row: dict) -> seo.RouteMeta:
    from api import privacy_redaction as pr
    from api.routes import search_postgres

    class Pool:
        def acquire(self):
            return _Conn(row)

    async def pool():
        return Pool()

    async def officials():
        by_place, by_state = pr.build_official_index(
            [{"state_code": "AL", "jurisdiction": "Exampleton", "full_name": "Alex Thistlewood", "office": "government"}]
        )
        pr._cache.update(at=pr.time.monotonic(), ok=True, by_place=by_place, by_state=by_state)

    monkeypatch.setattr(pr, "_cache", dict(pr._cache))
    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr(pr, "ensure_officials", officials)
    return asyncio.run(_FETCH_DETAIL(kind, rid, f"/{kind}/{rid}"))


@pytest.mark.parametrize("kind,rid", [("meetings", "4242"), ("decisions", "d-1"), ("bills", "b-1"), ("bodies", "al-x")])
def test_a_page_never_gives_search_engines_a_private_name_or_a_home_address(monkeypatch, kind, rid):
    m = _page(monkeypatch, kind, rid, dict(_ROWS[kind]))
    whole = json.dumps([m.title, m.description, m.body_html_extra, [c.name for c in m.breadcrumbs], m.jsonld])
    assert "Quillfeather" not in whole and "Elmwood" not in whole and "4127" not in whole
    assert "(address removed)" not in whole  # said in words instead (#5560)
    # the decision's area is known; a meeting's summary and a bill have none, and a committee's page lists the meeting by its date
    assert ("not shown" in whole) == (kind in ("meetings", "bills"))
    assert (f"a home in {_AREA}" in whole) == (kind in ("meetings", "decisions"))


def test_an_official_keeps_the_name_and_the_page_says_the_rest(monkeypatch):
    m = _page(monkeypatch, "meetings", "4242", dict(_ROWS["meetings"]))
    assert "Dana Q." in m.description and "Alex Thistlewood voted yes" in m.description
    assert f"Patio permit at a home in {_AREA} deferred two weeks" in m.body_html_extra
    d = _page(monkeypatch, "decisions", "d-1", dict(_ROWS["decisions"]))
    assert d.title.startswith(f"Patio permit at a home in {_AREA} deferred two weeks — Exampleton, AL")
    # the area and the resident's name never stand on one page
    assert "Dana" not in json.dumps([d.title, d.description, d.body_html_extra])


def test_a_school_boards_page_names_no_private_person(monkeypatch):
    row = {**_ROWS["decisions"], "meeting_name": "Exampleton Board of Education"}
    m = _page(monkeypatch, "decisions", "d-1", row)
    assert "Dana" not in json.dumps([m.title, m.description, m.body_html_extra])


def test_a_number_that_is_a_street_address_is_left_out(monkeypatch):
    row = {**_ROWS["bills"], "official_number": "85 Elmwood Road", "title": "Notice of Intent for 85 Elmwood Road"}
    m = _page(monkeypatch, "bills", "b-1", row)
    whole = json.dumps([m.title, m.description, m.body_html_extra, [c.name for c in m.breadcrumbs]])
    assert "85" not in whole and "Elmwood" not in whole
    assert m.title.startswith("Notice of Intent for an address (not shown)")
    numbered = _page(monkeypatch, "bills", "b-1", dict(_ROWS["bills"]))
    assert numbered.title.startswith("2026-14: ")


def test_the_outcome_is_filtered_too(monkeypatch):
    row = {**_ROWS["decisions"], "outcome": "Contract talks with Dana Quillfeather opened"}
    m = _page(monkeypatch, "decisions", "d-1", row)
    assert "Contract talks with a person opened" in m.body_html_extra  # this page gives the area of a home


def test_an_address_one_decision_hides_goes_from_the_whole_meeting_page(monkeypatch):
    row = {
        **_ROWS["meetings"],
        "headline_summary": "Work at 4127 Elmwood was approved.",
        "decision_pairs": [
            ["4127 Elmwood alterations approved", "The board approved a deck for the home at 4127 Elmwood Drive."],
            ["Plan approval for 4127 Elmwood", ""],
        ],
    }
    m = _page(monkeypatch, "meetings", "4242", row)
    whole = json.dumps([m.title, m.description, m.body_html_extra])
    assert "4127" not in whole and "Elmwood" not in whole


def test_a_label_the_filter_would_change_is_replaced_by_the_plain_one(monkeypatch):
    """A few committee names and meeting titles are really a video's title, with a resident's name in it."""
    row = {**_ROWS["bodies"], "body_name": "Dana Quillfeather Questions for Council"}
    m = _page(monkeypatch, "bodies", "al-x", row)
    whole = json.dumps([m.title, m.description, m.body_html_extra, [c.name for c in m.breadcrumbs]])
    assert "Dana" not in whole and "Quillfeather" not in whole and "4127" not in whole
    assert m.title.startswith("Governing body")
    assert "Governing body meeting, Oct 13, 2026" in m.body_html_extra


@pytest.mark.parametrize("title", ["Regular meeting, June 9, 2026", "Board meeting - Jan. 8, 2026", "April Board Meeting"])
def test_a_school_boards_meeting_titles_keep_their_dates(monkeypatch, title):
    from api import privacy_redaction as pr

    monkeypatch.setattr(pr, "ensure_officials", lambda: asyncio.sleep(0))
    row = {"meeting_title": title, "body_name": "Board of Education", "state_code": "AL", "jurisdiction_name": "Exampleton"}
    assert asyncio.run(seo_detail.private_row(row))["meeting_title"] == title


def test_a_page_built_without_the_officials_is_not_kept(monkeypatch):
    """The load failed: the page is right to show, but the next visit builds it again (#5547)."""
    built = []

    async def fetch(kind, rid, path):
        built.append(path)
        return seo.RouteMeta("A decision", "About it.", f"https://www.communityone.com{path}")

    held = {"yes": False}
    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    monkeypatch.setattr(seo_detail, "officials_loaded", lambda: held["yes"])
    first = asyncio.run(seo_detail.detail_meta("/decisions/d-77"))
    assert first.provisional
    held["yes"] = True
    second = asyncio.run(seo_detail.detail_meta("/decisions/d-77"))
    asyncio.run(seo_detail.detail_meta("/decisions/d-77"))
    assert not second.provisional and built == ["/decisions/d-77"] * 2


def test_a_slow_first_load_of_the_officials_pauses_nothing(monkeypatch):
    """The page keeps the default text, the load goes on, and the next page has its own (#5547)."""
    pages = []

    async def fetch(kind, rid, path):
        pages.append(path)
        return seo_detail.not_found_meta(path)

    async def slow_load():
        await asyncio.sleep(0.2)

    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    monkeypatch.setattr(seo_detail, "ensure_officials", slow_load)
    monkeypatch.setattr(seo_detail, "DETAIL_TIMEOUT_S", 0.05)

    async def visit():
        early = await asyncio.gather(*(seo_detail.detail_meta(f"/meetings/{n}") for n in range(1, 6)))
        await asyncio.sleep(0.25)
        monkeypatch.setattr(seo_detail, "ensure_officials", lambda: asyncio.sleep(0))
        return early, await seo_detail.detail_meta("/meetings/9")

    early, later = asyncio.run(visit())
    assert early == [None] * 5 and later is not None
    assert pages == ["/meetings/9"] and seo_detail._detail_state["fails"] == 0


def test_missing_record_is_noindex(monkeypatch):
    async def fetch(kind, rid, path):
        return seo_detail.not_found_meta(path)

    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    m = asyncio.run(seo_detail.detail_meta("/decisions/nope"))
    assert m.robots == "noindex, follow"


def test_warehouse_down_keeps_the_default_and_backs_off(monkeypatch, built_index):
    calls = []

    async def down(*a):
        calls.append(a)
        raise ConnectionError("down")

    monkeypatch.setattr(seo_detail, "_fetch_detail", down)
    for _ in range(5):
        h = _head(
            _get("/api/spa-shell", headers={"X-Original-URI": "/meetings/1"}).text
        )
        assert h.title == seo.DEFAULT_TITLE and h.meta["robots"] == "index, follow"
    assert (
        len(calls) == seo_detail.DETAIL_FAILS_BEFORE_PAUSE
    )  # paused after that many failures in a row


def test_slow_warehouse_times_out(monkeypatch):
    async def slow(*a):
        await asyncio.sleep(5)

    monkeypatch.setattr(seo_detail, "_fetch_detail", slow)
    monkeypatch.setattr(seo_detail, "DETAIL_TIMEOUT_S", 0.05)
    assert asyncio.run(seo_detail.detail_meta("/meetings/1")) is None


def test_sitemap_index_lists_detail_sitemaps(monkeypatch, stories):
    async def sections():
        return [
            "/sitemap-meetings-1.xml",
            "/sitemap-meetings-2.xml",
            "/sitemap-bodies-1.xml",
        ], True

    monkeypatch.setattr(seo_detail, "sitemap_sections", sections)
    assert _locs(_get("/sitemap.xml").text, "sitemap") == [
        f"{BASE}/sitemap-app.xml",
        f"{BASE}/sitemap-meetings-1.xml",
        f"{BASE}/sitemap-meetings-2.xml",
        f"{BASE}/sitemap-bodies-1.xml",
        f"{BASE}/docs/sitemap.xml",
    ]


def test_detail_sitemap_file(monkeypatch):
    async def chunk(kind, n):
        if (kind, n) != ("meetings", 2):
            return None
        return seo_detail.chunk_urls(
            "meetings",
            [{"id": 50_001, "lastmod": "2026-10-13"}, {"id": 50_002, "lastmod": None}],
        )

    monkeypatch.setattr(seo_detail, "sitemap_chunk", chunk)
    r = _get("/sitemap-meetings-2.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith(
        "application/xml"
    )
    root = ET.fromstring(r.text)
    urls = root.findall(f"{SM}url")
    assert [u.findtext(f"{SM}loc") for u in urls] == [
        f"{BASE}/meetings/50001",
        f"{BASE}/meetings/50002",
    ]
    assert (
        urls[0].findtext(f"{SM}lastmod") == "2026-10-13"
        and urls[1].find(f"{SM}lastmod") is None
    )
    assert _get("/sitemap-meetings-9.xml").status_code == 404
    assert (
        _get("/sitemap-app.xml").status_code == 200
    )  # the app sitemap still wins its own path


def test_concurrent_sitemap_misses_run_the_query_once():
    """#3541: crawlers that miss at the same moment share one query instead of each sorting the tables."""
    calls = 0

    async def load():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return {"meetings": [1, 50_001]}

    async def run():
        return await asyncio.gather(
            *(seo_detail._cached("starts", load) for _ in range(10))
        )

    results = asyncio.run(run())
    assert calls == 1
    assert all(r == {"meetings": [1, 50_001]} for r in results)


def test_failed_sitemap_refill_stores_nothing_and_the_next_request_retries():
    calls = 0

    async def flaky():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ConnectionError("warehouse asleep")
        return ["ok"]

    async def run():
        return await asyncio.gather(
            seo_detail._cached(("bills", 1), flaky),
            seo_detail._cached(("bills", 1), flaky),
            return_exceptions=True,
        )

    first, second = asyncio.run(run())
    assert isinstance(first, ConnectionError)
    assert second == ["ok"] and calls == 2
    assert asyncio.run(seo_detail._cached(("bills", 1), flaky)) == ["ok"] and calls == 2


def test_sitemap_queries_keep_student_events_and_people_out():
    for k in ("meetings", "decisions", "bills"):
        assert "meeting_title" in seo_detail.SITEMAP_KINDS[k].base_sql, k
    assert set(seo_detail.SITEMAP_KINDS) == {"meetings", "bodies", "decisions", "bills", "community"}


# --- Hosted community pages (#3913) ------------------------------------------------------------------------------

_COMMUNITY_ROW = {
    "jurisdiction_id": "geo_0100124",
    "name": "Abbeville",
    "display_name": "Abbeville",
    "state_code": "AL",
    "state": "Alabama",
    "jurisdiction_category": "municipality",
    "is_government": True,
    "website_url": None,
    "governing_basis": None,
}


def test_community_sitemap_lists_only_eligible_places():
    sql = seo_detail.SITEMAP_KINDS["community"].base_sql
    assert "FROM jurisdictions j" in sql and seo_detail.ELIGIBLE_WHERE.strip() in sql
    urls = seo_detail.chunk_urls("community", [{"id": "geo_0100124", "lastmod": None}])
    assert urls[0].loc.endswith("/community/geo_0100124")
    assert seo_detail.parse_detail("/community/geo_0100124") == ("community", "geo_0100124")


def test_community_meta_says_a_communityone_page_never_official():
    m = seo_detail.community_meta(_COMMUNITY_ROW)
    assert m.title == "A CommunityOne page about Abbeville, Alabama | CommunityOne"
    assert m.description.startswith("A CommunityOne page about Abbeville, Alabama:")
    assert m.description.endswith("Not a government website.")
    assert m.canonical.endswith("/community/geo_0100124")
    assert m.robots == "index, follow"
    for text in (m.title, m.description, m.heading):
        assert "official website" not in text.lower() and "official site" not in text.lower()


def test_community_meta_noindex_for_a_place_with_its_own_website_or_a_district():
    row = {**_COMMUNITY_ROW, "website_url": "https://www.cityofabbeville.example"}
    assert seo_detail.community_meta(row).robots == "noindex, follow"
    district = {**_COMMUNITY_ROW, "jurisdiction_category": "special_district"}
    assert seo_detail.community_meta(district).robots == "noindex, follow"


def test_student_event_decision_and_bill_are_noindex():
    d = {
        "event_decision_id": "d1",
        "headline": "Awards night",
        "is_public_meeting": False,
    }
    b = {"event_bill_id": "b1", "official_number": "R-1", "is_public_meeting": False}
    assert seo_detail.decision_meta(d).robots == "noindex, follow"
    assert seo_detail.bill_meta(b).robots == "noindex, follow"
    assert (
        seo_detail.decision_meta({**d, "is_public_meeting": None}).robots
        == "index, follow"
    )


def test_detail_sql_reads_student_flag_and_uses_indexed_video_id():
    for sql in (seo_detail.MEETING_SQL, seo_detail.DECISION_SQL, seo_detail.BILL_SQL):
        assert "is_public_meeting" in sql and "sx.video_id = em.video_id" in sql
    assert "event_meeting_id = em.event_meeting_id" not in seo_detail.MEETING_SQL


def test_sitemap_chunks_page_by_start_id_not_offset(monkeypatch):
    starts = {"meetings": [1, 50_007, 100_013], "bodies": []}
    calls = []

    async def fake_starts():
        return starts

    class Conn:
        async def fetch(self, sql, *args):
            calls.append((sql, args))
            return [{"id": args[0], "lastmod": None}]

    class Pool:
        def acquire(self):
            class Ctx:
                async def __aenter__(self):
                    return Conn()

                async def __aexit__(self, *a):
                    return False

            return Ctx()

    async def get_pool():
        return Pool()

    import api.routes.search_postgres as sp

    monkeypatch.setattr(seo_detail, "_chunk_starts", fake_starts)
    monkeypatch.setattr(sp, "get_db_pool", get_pool)
    mid = asyncio.run(seo_detail.sitemap_chunk("meetings", 2))
    last = asyncio.run(seo_detail.sitemap_chunk("meetings", 3))
    assert [u.loc for u in mid] == [f"{BASE}/meetings/50007"]
    assert (
        calls[0][1] == (50_007, 100_013)
        and "id < $2" in calls[0][0]
        and "OFFSET" not in calls[0][0]
    )
    assert calls[1][1] == (100_013,) and "id < $2" not in calls[1][0]
    assert last[0].loc == f"{BASE}/meetings/100013"
    assert asyncio.run(seo_detail.sitemap_chunk("meetings", 4)) is None
    assert asyncio.run(seo_detail.sitemap_chunk("bodies", 1)) is None


def test_one_slow_lookup_does_not_pause_the_others(monkeypatch):
    calls = []

    async def flaky(kind, rid, path):
        calls.append(rid)
        if rid == "1":
            raise TimeoutError
        return seo_detail.not_found_meta(path)

    monkeypatch.setattr(seo_detail, "_fetch_detail", flaky)
    assert asyncio.run(seo_detail.detail_meta("/meetings/1")) is None
    assert asyncio.run(seo_detail.detail_meta("/meetings/2")) is not None
    assert calls == ["1", "2"]


# ---------------------------------------------------------------------------
# Person pages (#2224): indexed only for a public official on the record
# ---------------------------------------------------------------------------

OFFICIAL_ID = "ocd-membership/00000000-0000-0000-0000-000000000001"


def _role_lookup(monkeypatch, rows):
    """Stub the warehouse with a person_government lookup: ``rows`` maps person_id to its row."""
    calls = []

    class Conn:
        async def fetchrow(self, sql, *args):
            calls.append((sql, args))
            return rows.get(args[0])

    class Pool:
        def acquire(self):
            class Ctx:
                async def __aenter__(self):
                    return Conn()

                async def __aexit__(self, *a):
                    return False

            return Ctx()

    async def get_pool():
        return Pool()

    import api.routes.search_postgres as sp

    monkeypatch.setattr(seo_detail, "_fetch_detail", _REAL_FETCH_DETAIL)
    monkeypatch.setattr(sp, "get_db_pool", get_pool)
    return calls


_REAL_FETCH_DETAIL = seo_detail._fetch_detail


def test_person_page_without_the_warehouse_is_noindex():
    # Unknown role (no lookup yet, or the warehouse is down): not indexed.
    assert seo.route_meta("/person/abc").robots == "noindex, follow"
    assert seo.route_meta(f"/person/{OFFICIAL_ID}").robots == "noindex, follow"


def test_person_page_of_a_public_official_is_indexed(monkeypatch, built_index):
    calls = _role_lookup(
        monkeypatch, {OFFICIAL_ID: {"person_id": OFFICIAL_ID, "title": "Mayor"}}
    )
    encoded = "/person/ocd-membership%2F00000000-0000-0000-0000-000000000001"
    h = _head(_get("/api/spa-shell", headers={"X-Original-URI": encoded}).text)
    assert h.meta["robots"] == "index, follow"
    assert calls and "person_government" in calls[0][0]
    assert calls[0][1] == (OFFICIAL_ID,)


def test_person_page_of_a_private_or_unknown_person_is_noindex(
    monkeypatch, built_index
):
    calls = _role_lookup(monkeypatch, {})
    h = _head(
        _get(
            "/api/spa-shell", headers={"X-Original-URI": "/person/resident-uid-1"}
        ).text
    )
    assert h.meta["robots"] == "noindex, follow"
    assert calls[0][1] == ("resident-uid-1",)


def test_person_page_stays_noindex_when_the_role_lookup_fails(built_index):
    # The autouse fixture makes every lookup fail: the default for a person is noindex.
    h = _head(_get("/api/spa-shell", headers={"X-Original-URI": "/person/abc"}).text)
    assert h.meta["robots"] == "noindex, follow"


def test_person_meta_builder():
    assert seo_detail.person_meta("/person/x", None).robots == "noindex, follow"
    assert (
        seo_detail.person_meta("/person/x", {"person_id": "x"}).robots
        == "index, follow"
    )
    assert seo_detail.PERSON_ROLE_SQL.count("person_government") == 1


# --- #3541: an answer built while the warehouse didn't answer is kept a minute by nginx, not a day -----------------


def _stories_down(monkeypatch):
    async def down():
        raise ConnectionError("warehouse down")

    monkeypatch.setattr(seo, "_fetch_stories", down)
    seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)


def test_detail_shell_without_its_record_is_kept_a_minute(monkeypatch, built_index):
    # The autouse fixture's warehouse is down: the shell carries the default meta.
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/meetings/1"})
    assert r.status_code == 200 and _head(r.text).title == seo.DEFAULT_TITLE
    assert r.headers["x-accel-expires"] == "60"
    assert "no-store" in r.headers["cache-control"]  # browsers still never keep it
    # Paused after repeated failures, detail_meta returns None without trying: still marked.
    seo_detail._detail_state["retry_at"] = 1e18
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/person/abc"})
    assert r.headers["x-accel-expires"] == "60"


def test_detail_shell_with_its_record_is_not_marked(monkeypatch, built_index):
    async def fetch(kind, rid, path):
        return seo_detail.meeting_meta(MEETING_ROW)

    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/meetings/4242"})
    assert "x-accel-expires" not in r.headers


def test_missing_record_shell_is_not_marked(monkeypatch, built_index):
    async def fetch(kind, rid, path):
        return seo_detail.not_found_meta(path)

    monkeypatch.setattr(seo_detail, "_fetch_detail", fetch)
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/decisions/nope"})
    assert "x-accel-expires" not in r.headers


def test_plain_page_shell_is_not_marked_when_the_warehouse_is_down(built_index):
    for uri in ("/", "/settings"):
        assert "x-accel-expires" not in _get(f"/api/spa-shell?uri={uri}").headers


def test_story_shell_is_marked_only_when_stories_could_not_load(
    monkeypatch, stories, built_index
):
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns"})
    assert "x-accel-expires" not in r.headers
    _stories_down(monkeypatch)
    r = _get("/api/spa-shell", headers={"X-Original-URI": "/stories/guns"})
    assert r.headers["x-accel-expires"] == "60"


def test_sitemap_index_is_marked_when_detail_sections_are_incomplete(
    monkeypatch, stories
):
    r = _get("/sitemap.xml")
    assert r.status_code == 200 and "x-accel-expires" not in r.headers

    async def partial():
        return ["/sitemap-meetings-1.xml"], False

    monkeypatch.setattr(seo_detail, "sitemap_sections", partial)
    r = _get("/sitemap.xml")
    assert r.headers["x-accel-expires"] == "60"
    assert r.headers["cache-control"] == "public, max-age=3600"


def test_sitemap_index_and_app_sitemap_are_marked_when_stories_could_not_load(
    monkeypatch,
):
    _stories_down(monkeypatch)
    try:
        assert _get("/sitemap.xml").headers["x-accel-expires"] == "60"
        assert _get("/sitemap-app.xml").headers["x-accel-expires"] == "60"
    finally:
        seo._stories_cache.update(at=0.0, value=None, retry_at=0.0)


def test_app_sitemap_is_not_marked_with_stories(stories):
    assert "x-accel-expires" not in _get("/sitemap-app.xml").headers


# The autouse fixture stubs sitemap_sections; this is the module's own, taken at import.
_REAL_SITEMAP_SECTIONS = seo_detail.sitemap_sections


def test_sitemap_sections_reports_whether_every_kind_was_read(monkeypatch):
    async def failing():
        raise ConnectionError("down")

    monkeypatch.setattr(seo_detail, "_chunk_starts", failing)
    assert asyncio.run(_REAL_SITEMAP_SECTIONS()) == ([], False)

    async def partial():
        return {"meetings": [1, 50_001]}

    monkeypatch.setattr(seo_detail, "_chunk_starts", partial)
    sections, complete = asyncio.run(_REAL_SITEMAP_SECTIONS())
    assert sections == ["/sitemap-meetings-1.xml", "/sitemap-meetings-2.xml"]
    assert complete is False

    async def whole():
        return {k: [1] for k in seo_detail.SITEMAP_KINDS}

    monkeypatch.setattr(seo_detail, "_chunk_starts", whole)
    sections, complete = asyncio.run(_REAL_SITEMAP_SECTIONS())
    assert complete is True and len(sections) == len(seo_detail.SITEMAP_KINDS)


# --- #1939: a city-scoped story previews with its city ----------------------------------------------------------------


def test_city_scoped_story_previews_with_the_city(stories, built_index):
    h = _head(
        _get(
            "/api/spa-shell",
            headers={"X-Original-URI": "/stories/guns/alabama?city=Tuscaloosa&screen=overview"},
        ).text
    )
    assert h.title == "Firearms in Tuscaloosa, Alabama — Data story | CommunityOne"
    assert h.meta["og:title"] == h.title and h.meta["twitter:title"] == h.title
    assert h.meta["description"].startswith("Tuscaloosa, Alabama: ")
    # The page is the state's: canonical and index rules stay with it; the preview links the shared city scope.
    assert h.canonical == f"{BASE}/stories/guns/alabama"
    assert h.meta["robots"] == "noindex, follow"
    assert h.meta["og:url"] == f"{BASE}/stories/guns/alabama?city=Tuscaloosa"
    assert h.meta["twitter:url"] == h.meta["og:url"]


def test_city_is_named_only_with_a_state_and_a_place_shaped_value(stories):
    assert seo.route_meta("/stories/guns", {"city": ["Tuscaloosa"]}, stories).title == (
        "Firearms — Data story | CommunityOne"
    )
    junk = seo.route_meta("/stories/guns/alabama", {"city": ["<script>x</script>"]}, stories)
    assert junk.title == "Firearms in Alabama — Data story | CommunityOne"
    assert junk.og_url == "" and junk.robots == "index, follow"
    assert seo.city_label("  Coeur   d'Alene ", "ID") == "Coeur d'Alene, Idaho"
    assert seo.city_label("x" * 41, "AL") is None
    assert seo.city_label("Tuscaloosa", "ZZ") is None
