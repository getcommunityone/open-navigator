"""Offline tests for ingestion.jurisdiction_urls.check (httpx.MockTransport)."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from ingestion.jurisdiction_urls import check as c


def _run(candidates, handler, throttle=None, on_batch=None):
    async def go():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            follow_redirects=True,
            headers={"User-Agent": c.USER_AGENT},
        ) as client:
            return await c.run_checks(candidates, client, on_batch, throttle=throttle)

    return asyncio.run(go())


def _fast():
    return c.HostThrottle(min_interval=0.0)


def test_normalize_and_names():
    assert c.normalize_url("www.foo.gov") == "https://www.foo.gov"
    assert c.normalize_url(" ") is None and c.normalize_url(None) is None
    assert c.norm_name("City of Foo Springs") == c.norm_name("Foo Springs city")


def test_head_ok_and_redirect_row_shape():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/old":
            return httpx.Response(301, headers={"location": "https://a.gov/new"})
        return httpx.Response(200)

    [r] = _run([c.Candidate("j1", "https://a.gov/old", "gsa")], handler, _fast())
    assert (r.jurisdiction_id, r.url, r.source) == ("j1", "https://a.gov/old", "gsa")
    assert (
        r.status_code == 200 and r.final_url == "https://a.gov/new" and r.error is None
    )
    assert r.checked_at.tzinfo is not None


def test_head_405_falls_back_to_get():
    methods = []

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        methods.append(req.method)
        return httpx.Response(405 if req.method == "HEAD" else 200)

    [r] = _run([c.Candidate("j", "https://a.gov/", "x")], handler, _fast())
    assert methods == ["HEAD", "GET"] and r.status_code == 200


def test_robots_disallow_not_fetched():
    seen = []

    def handler(req):
        seen.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /")
        return httpx.Response(200)

    [r] = _run([c.Candidate("j", "https://a.org/page", "x")], handler, _fast())
    assert r.error == "robots" and r.status_code is None
    assert seen == ["/robots.txt"]


@pytest.mark.parametrize("url", ["https://a.gov/", "https://www.co.a.pa.us/"])
def test_a_government_site_is_public_whatever_its_robots_file_says(url, monkeypatch):
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(c.asyncio, "sleep", sleep)

    def handler(req, delay="7"):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text=f"User-agent: *\nCrawl-delay: {delay}\nDisallow: /")
        return httpx.Response(200)

    [r] = _run([c.Candidate("j", url, "x")], handler, _fast())
    assert (r.status_code, r.error) == (200, None) and 7.0 in waits  # the wait it asks for is kept
    [r] = _run([c.Candidate("j", url, "x")], lambda req: handler(req, "600"), _fast())
    assert r.error == "robots"


def test_429_blocks_host_for_rest_of_run():
    calls = []

    def handler(req):
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429)

    cands = [
        c.Candidate("j1", "https://a.gov/1", "x"),
        c.Candidate("j2", "https://a.gov/2", "x"),
    ]
    r1, r2 = _run(cands, handler, _fast())
    assert (
        r1.status_code == 429 and r2.status_code == 429 and r2.error == "host_blocked"
    )
    assert "/2" not in calls


def test_network_error_recorded():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        raise httpx.ConnectError("boom")

    [r] = _run([c.Candidate("j", "https://a.gov/", "x")], handler, _fast())
    assert r.status_code is None and r.error.startswith("ConnectError")


def test_a_site_that_answers_only_at_www_is_found():
    asked = []

    def handler(req):
        asked.append(req.url.host)
        if not req.url.host.startswith("www."):
            raise httpx.ConnectError("[Errno -5] No address associated with hostname")
        if req.url.host == "www.gone.gov":
            raise httpx.ConnectError("[Errno -2] Name or service not known")
        return httpx.Response(404 if req.url.path == "/robots.txt" else 200)

    cands = [c.Candidate("j", f"https://{h}.gov/", "x") for h in ("a", "gone")]
    found, gone = sorted(_run(cands, handler, _fast()), key=lambda r: r.url)
    # Recorded under the address we hold, so it is still that address's answer.
    assert (found.url, found.status_code) == ("https://a.gov/", 200)
    assert found.final_url == "https://www.a.gov/"
    assert gone.status_code is None and "Errno -5" in gone.error


def test_www_is_not_tried_for_any_other_failure():
    asked = []

    def handler(req):
        asked.append(req.url.host)
        raise httpx.ConnectError("boom")

    _run([c.Candidate("j", "https://a.gov/", "x")], handler, _fast())
    assert set(asked) == {"a.gov"}


def test_throttle_interval_and_single_in_flight():
    now = [0.0]
    t = c.HostThrottle(min_interval=2.0, clock=lambda: now[0])
    assert t.wait_needed("h") == 0.0
    t.mark("h")
    now[0] = 0.5
    assert t.wait_needed("h") == 1.5
    now[0] = 3.0
    assert t.wait_needed("h") == 0.0

    def handler(req):
        return httpx.Response(404 if req.url.path == "/robots.txt" else 200)

    assert t.lock("h") is t.lock("h") and t.lock("h") is not t.lock("g")
    cands = [c.Candidate(f"j{i}", f"https://a.gov/{i}", "x") for i in range(5)]
    res = _run(cands, handler, _fast())
    assert len(res) == 5


def test_batches_written():
    batches = []

    def handler(req):
        return httpx.Response(404 if req.url.path == "/robots.txt" else 200)

    cands = [c.Candidate("j", f"https://h{i}.gov/", "x") for i in range(3)]
    _run(cands, handler, _fast(), on_batch=batches.append)
    assert sum(len(b) for b in batches) == 3


def test_summarize():
    mk = lambda s, f, e=None: c.CheckResult("j", "https://a.gov", None, s, f, e, "x")
    s = c.summarize(
        [mk(200, "https://a.gov/"), mk(200, "https://b.gov"), mk(None, None, "robots")]
    )
    assert s["status"] == {200: 2, "robots": 1} and s["final_url_differs"] == 1


def test_several_sites_takes_places_with_more_than_one_site_most_recordings_first():
    """#5738: one address per site, places with one site left out, busiest place first."""
    cands = [
        c.Candidate("quiet", "https://a.gov", "gsa"),
        c.Candidate("quiet", "https://b.org", "wikidata"),
        c.Candidate("one", "https://c.gov", "gsa"),
        c.Candidate("one", "http://www.c.gov/", "league"),
        c.Candidate("busy", "https://d.gov", "gsa"),
        c.Candidate("busy", "https://e.gov", "gsa"),
        c.Candidate("busy", "http://www.e.gov", "wikipedia"),
    ]
    out = c.several_sites(cands, {"busy": 9})
    assert [(x.jurisdiction_id, x.url) for x in out] == [
        ("busy", "https://d.gov"),
        ("busy", "https://e.gov"),
        ("quiet", "https://a.gov"),
        ("quiet", "https://b.org"),
    ]


def _page(title, about=""):
    return f'<html><head><title>{title}</title><meta name="description" content="{about}"></head><body>x</body></html>'


def test_a_site_somebody_else_took_over_fails_the_check():
    """Every page here is made up."""
    pages = {
        "town.org": _page("Situs Slot Online &amp; Togel"),
        "parked.com": _page("parked.com", "This domain may be for sale"),
        "casinotown.org": _page("City of Casinotown", "Meetings, permits and casino district parking"),
    }

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, html=pages[req.url.host])

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            checker = c.UrlChecker(client, _fast(), read_page=True)
            cands = [c.Candidate(h, f"https://{h}", "page_read") for h in pages]
            return await c.run_checks(cands, client, checker=checker), checker.titles

    results, titles = asyncio.run(go())
    assert {r.jurisdiction_id: r.error for r in results} == {
        "town.org": "taken_over: gambling",
        "parked.com": "taken_over: domain for sale",
        "casinotown.org": None,
    }
    assert titles[("town.org", "https://town.org")] == "Situs Slot Online & Togel"


def test_only_a_title_mostly_in_another_alphabet_is_flagged():
    assert c.taken_over(_page("Городской портал новостей")) == "title in another alphabet"
    assert c.taken_over(_page("Doña Ana County · Cañon City")) is None


@pytest.mark.parametrize(
    ("title", "about", "why"),
    [
        ("The domain name testville.example is for sale", "", "domain for sale"),
        ("testville.com is for sale", "", "domain for sale"),
        ("Slot777 Login", "", "gambling"),
        ("Testville", "Testville's best togel dan slot online", "gambling"),
        ("Account Suspended", "", "account suspended"),
        ("Situs Address Search - Example County Assessor", "", None),
        ("Meet Mayor Judi Example", "Call (xxx) xxx-xxxx", None),
        ("Sports betting tax hearing", "Funeral escorts and permits", None),
        ("Domain Road Park", "Parking and trails", None),
    ],
)
def test_takeover_words(title, about, why):
    assert c.taken_over(_page(title, about)) == why


def test_an_ordinary_check_reads_a_page_that_was_taken_over_before():
    """Otherwise the next ordinary check would only see that the address answers, and pass it."""

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, html=_page("Situs Slot Online"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            checker = c.UrlChecker(client, _fast())
            checker.reread = {("j", "town.org")}
            return await c.run_checks([c.Candidate("j", "http://www.town.org/", "wikidata")], client, checker=checker)

    assert asyncio.run(go())[0].error == "taken_over: gambling"


def _body(title, body):
    return f"<html><head><title>{title}</title></head><body>{body}</body></html>"


@pytest.mark.parametrize(
    ("name", "kind", "page", "proof"),
    [
        # every page here is made up
        ("Testville", "city", _body("Home", "<h1>City of Testville</h1><p>The Mayor and Council meet Monday.</p>"), True),
        ("Testville", "city", _body("City of Testville", ""), True),
        ("St. Example", "city", _body("Saint Example", "City Hall hours"), True),
        ("Doña Example County", "county", _body("Dona Example", "Board of Supervisors"), True),
        ("O'Example Unified School District", "school_district", _body("Home", "OExample students"), True),
        # somebody else's page at a lapsed address, whatever it sells
        ("Testville", "city", _body("Fish drying machines", "cityoftestville.org sells dryers"), False),
        ("Testville", "city", _body("Testville Pharmacy", "Prescriptions in Testville"), False),
        ("Testville", "city", _body("Testville Chamber of Commerce", "City Hall, Testville"), False),
        ("Testville", "city", _body("Testville Beekeeping Guide", "Testville city council"), False),
        ("Testville", "city", _body("Visit Testville", "City Hall, Testville"), False),
        ("Guide Rock", "city", _body("Guide Rock", "City Hall, Guide Rock"), True),
        # another place, and a name that is only part of a longer word
        ("Testville", "city", _body("City of Otherville", "Mayor and Council"), False),
        ("Test", "city", _body("City of Testville", "Mayor and Council"), False),
        # words nobody sees on the page prove nothing
        ("Testville", "city", _body("Home", "<script>var a='City of Testville mayor'</script>"), False),
        # a bot check or an empty page: we didn't read it
        ("Testville", "city", _body("One moment, please...", "City of Testville mayor"), False),
        ("Testville", "city", _body("", ""), False),
    ],
)
def test_a_page_has_to_prove_whose_it_is(name, kind, page, proof):
    assert c.names_its_place(page, name, kind) is proof


def test_a_page_read_says_whether_the_page_names_its_place():
    """A page that doesn't is not a failed check: a bot check or a page drawn by a script can still be the right site."""
    pages = {"a.org": _body("City of Testville", "Mayor"), "b.org": _body("One moment, please...", "")}

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.host not in ("www.a.org", "b.org"):
            raise httpx.ConnectError("[Errno -2] Name or service not known")
        return httpx.Response(200, html=pages[req.url.host.removeprefix("www.")])

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            cands = [c.Candidate(h, f"https://{h}", c.PAGE_READ, "Testville", "city") for h in pages]
            return await c.run_checks(cands, client, throttle=_fast(), checker=c.UrlChecker(client, _fast(), read_page=True))

    found = {r.jurisdiction_id: (r.source, r.error) for r in asyncio.run(go())}
    assert found == {"a.org": ("page_named", None), "b.org": ("page_read", None)}


def test_a_page_read_takes_the_sites_never_checked_too():
    # Only a site on a government domain that we have checked, or one that failed for good, has nothing left to read.
    shown = [(f"{n}_1", f"https://{n}", n.split(".")[0], "city") for n in
             ("new.org", "new.gov", "works.org", "works.gov", "gone.org", "slow.org", "named.org", "closed.org", "later.org", "robots.gov", "robots.org")]
    checks = [
        ("works.org_1", "http://www.works.org/", True, None, False, False, False),
        ("works.gov_1", "https://works.gov", True, None, False, False, False),
        ("gone.org_1", "https://gone.org", False, None, False, False, False),
        ("slow.org_1", "https://slow.org", True, None, False, False, False),
        ("named.org_1", "https://named.org", True, None, True, False, False),
        ("closed.org_1", "https://closed.org", False, None, False, True, False),
        ("later.org_1", "https://later.org", True, None, False, False, False),
        ("later.org_1", "https://later.org", False, None, False, True, False),
        ("robots.gov_1", "https://robots.gov", False, None, True, True, True),
        ("robots.org_1", "https://robots.org", False, None, True, True, True),
    ]

    class Result(list):
        def all(self):
            return list(self)

    answers = [Result(shown), Result(checks)]

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, *_):
            return answers.pop(0)

    class Engine:
        def connect(self):
            return Conn()

    assert [x.jurisdiction_id for x in c.load_pages_to_read(Engine(), 30)] == [
        "new.org_1", "new.gov_1", "works.org_1", "slow.org_1", "later.org_1", "robots.gov_1"]


def test_the_home_line_is_tried_once_and_only_after_a_page_read(capsys):
    seen = []

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, statement, *_):
            seen.append(str(statement))
            return type("R", (), {"all": lambda self: [("a_1", "https://a.gov", "A", "city")]})()

    engine = type("E", (), {"connect": lambda self: Conn()})()
    assert [x.url for x in c.load_refused(engine)] == ["https://a.gov"]
    assert "IS DISTINCT FROM 'home_line'" in seen[0] and "last.status_code = 403" in seen[0]
    with pytest.raises(SystemExit):
        c.main(["--home-line"])
    assert "need --read-page" in capsys.readouterr().err


def test_a_mistyped_address_is_a_failed_check_not_the_end_of_the_run():
    rows = _run([c.Candidate("a", "https://http:www.a.org", "x"), c.Candidate("b", "https://b.org", "x")],
                lambda request: httpx.Response(200))
    assert {r.jurisdiction_id: r.status_code for r in rows} == {"a": None, "b": 200}
