"""Government programs that help businesses (#2836): only what an official page says."""
from __future__ import annotations

import httpx
from ingestion.business_programs import load as bp

PROGRAM = bp.Program("p", "A program", "An agency", "https://a.gov/p#part", "The agency's program lends to small firms.")

LIST = """
<div><h3><span>Alabama: <a href="/mep/centers/one" hreflang="en">Center One &amp; Co</a></span></h3>
<strong>Center Director: </strong><span>A Person</span><a href="https://www.nist.gov/x">x</a>
<a href="https://one.example.org/">https://one.example.org/</a></div>
<div><h3><span>Iowa: <a href="/mep/centers/two" hreflang="en">Center Two</a></span></h3><span>555-0100</span></div>
<div><h3><span>Atlantis: <a href="/mep/centers/three" hreflang="en">Center Three</a></span></h3></div>
"""


def test_a_program_is_kept_only_while_its_page_says_the_sentence():
    page = "<p>The agency\u2019s <a href='#'>program</a>\n lends to small firms<b>.</b></p>"
    assert bp.federal_row(PROGRAM, page)["description"] == PROGRAM.description
    assert bp.federal_row(PROGRAM, "<p>This program has ended.</p>") is None


def test_state_centers_carry_no_person_and_fall_back_to_the_nist_page():
    one, two = bp.state_rows(LIST)
    assert (one["name"], one["state_code"], one["website_url"]) == ("Center One & Co", "AL", "https://one.example.org/")
    assert two["website_url"] == "https://www.nist.gov/mep/centers/two"
    assert "A Person" not in str(one) and "555-0100" not in str(two)


def test_a_refusal_stops_that_host_and_a_dropped_connection_gets_one_more_try():
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if request.url.host == "no.gov":
            return httpx.Response(403)
        if request.url.host == "check.gov":
            return httpx.Response(200, text="<title>Just a moment...</title>")
        if len([u for u in asked if "drops.gov" in u]) == 1:
            raise httpx.RemoteProtocolError("dropped")
        return httpx.Response(200, text="ok")

    urls = ["https://no.gov/1", "https://no.gov/2", "https://check.gov/1", "https://check.gov/2", "https://drops.gov/1"]
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        assert bp.read_pages(client, urls, delay=0) == {"https://drops.gov/1": "ok"}
    assert asked == ["https://no.gov/1", "https://check.gov/1", "https://drops.gov/1", "https://drops.gov/1"]


def test_a_short_state_list_is_not_saved(monkeypatch):
    monkeypatch.setattr(bp, "FEDERAL", (PROGRAM,))
    pages = {"https://a.gov/p": f"<p>{PROGRAM.description}</p>", bp.MEP_LIST: LIST}
    monkeypatch.setattr(bp, "read_pages", lambda *_: pages)
    assert [r["program_id"] for r in bp.fetch(None)] == ["p"]


def test_program_ids_are_unique_and_every_page_is_the_governments_own():
    assert len({p.program_id for p in bp.FEDERAL}) == len(bp.FEDERAL)
    assert all(bp.urlsplit(p.url).netloc.endswith(".gov") for p in bp.FEDERAL)
