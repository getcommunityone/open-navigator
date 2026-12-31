"""The Wayback Machine lookup of government agendas and minutes (#5717): no network, no database."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import httpx
import pytest
from ingestion.internet_archive import government_documents as g
from ingestion.internet_archive.meeting_links import own_website_host

SAMPLE = (
    Path(__file__).parent / "fixtures" / "internet_archive" / "government_documents_sample_40.csv"
)
HEADER = ["original", "timestamp", "mimetype"]


@pytest.fixture(autouse=True)
def _no_home_line(monkeypatch):
    """A made-up refused connection never sends a real request over the home line."""
    monkeypatch.setenv("OPEN_NAVIGATOR_DIRECT_FALLBACK", "0")


def _wayback(handler, sleeps: list[float] | None = None) -> g.StrictWayback:
    client = httpx.Client(
        transport=httpx.MockTransport(handler), headers={"User-Agent": g.USER_AGENT}
    )
    return g.StrictWayback(client, sleep=(sleeps if sleeps is not None else []).append)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _summary(out: Path) -> dict:
    return json.loads((out / "summary.json").read_text(encoding="utf-8"))


PLACES = [g.Place("city_1", "onetown.gov"), g.Place("city_2", "twotown.org"), g.Place("city_3", "c.gov")]


def test_the_question_asked_of_the_wayback_machine():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=[])

    assert g.lookup(_wayback(handler), "onetown.gov") == []
    params = seen[0].url.params
    assert str(seen[0].url).startswith("https://web.archive.org/cdx/search/cdx?")
    assert params["url"] == "onetown.gov" and params["matchType"] == "domain"
    assert params["from"] == "2025" and params["limit"] == "500" and params["collapse"] == "urlkey"
    assert params.get_list("filter") == ["statuscode:200", "urlkey:.*(agenda|minutes).*"]
    assert seen[0].headers["user-agent"].startswith("open-navigator/")


def test_parse_cdx():
    body = json.dumps([HEADER, ["https://x.gov/a.pdf", "20260105120000", "application/pdf"]])
    assert g.parse_cdx(body) == [
        g.Capture("https://x.gov/a.pdf", "2026-01-05T12:00:00Z", "application/pdf")
    ]
    assert g.parse_cdx("") == [] and g.parse_cdx("[]") == []
    with pytest.raises(ValueError):
        g.parse_cdx("<html>busy</html>")


@pytest.mark.parametrize(
    ("url", "recent"),
    [
        ("https://x.gov/AgendaCenter/ViewFile/Agenda/_01052026-260", True),
        ("https://x.gov/files/2025-03-02%20minutes.pdf", True),
        ("https://x.gov/files/20260302_agenda.pdf", True),
        ("https://x.gov/agendas/2026/june.pdf", True),
        ("https://x.gov/agendas/2019/june.pdf", False),
        ("https://x.gov/DocumentCenter/View/12026/agenda", False),
        ("https://x.gov/agendacenter", False),
    ],
)
def test_names_recent_year(url, recent):
    assert g.names_recent_year(url) is recent


def test_run_writes_documents_places_and_summary(tmp_path):
    def handler(request):
        host = request.url.params["url"]
        if host == "onetown.gov":
            return httpx.Response(
                200,
                json=[
                    HEADER,
                    [
                        "https://onetown.gov/AgendaCenter/ViewFile/Agenda/_01052026-2",
                        "20260106000000",
                        "application/pdf",
                    ],
                    ["https://onetown.gov/agendacenter", "20250106000000", "text/html"],
                ],
            )
        if host == "twotown.org":
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    assert g.run(PLACES, tmp_path, _wayback(handler)) == 0
    documents = _rows(tmp_path / "documents.csv")
    assert list(documents[0]) == list(g.DOCUMENT_COLUMNS)
    assert documents[0]["jurisdiction_id"] == "city_1"
    assert documents[0]["capture_time"] == "2026-01-06T00:00:00Z"
    assert [r["status"] for r in _rows(tmp_path / "places.csv")] == ["read", "read", "failed"]
    summary = _summary(tmp_path)
    assert summary["places_read"] == 2 and summary["places_failed"] == 1
    assert summary["places_with_an_agenda_or_minutes_address"] == 1
    assert summary["places_with_a_pdf_or_word_file"] == 1
    assert summary["places_with_an_address_naming_2025_or_later"] == 1
    assert summary["places_with_one_meetings_file"] == 1
    assert summary["addresses"] == 2 and summary["places_not_reached"] == 0
    assert summary["stopped"] is None


def _answers(*statuses):
    """Answer the first place, then each status in turn."""
    calls = []
    left = list(statuses)

    def handler(request):
        calls.append(request.url.params["url"])
        if len(calls) == 1:
            return httpx.Response(
                200, json=[HEADER, ["https://onetown.gov/minutes.pdf", "20260101000000", "x"]]
            )
        status, headers = left.pop(0)
        return httpx.Response(status, headers=headers, json=[])

    return handler, calls


def test_a_403_stops_and_keeps_what_was_read(tmp_path):
    handler, calls = _answers((403, {}))
    assert g.run(PLACES, tmp_path, _wayback(handler)) == 3
    assert calls == ["onetown.gov", "twotown.org"]
    assert len(_rows(tmp_path / "documents.csv")) == 1
    summary = _summary(tmp_path)
    assert summary["places_read"] == 1 and summary["places_not_reached"] == 2
    assert summary["stopped"].startswith("stopped at twotown.org: ")


def test_a_429_is_waited_out_once_and_a_second_stops(tmp_path):
    wait = {"Retry-After": "30"}
    handler, calls = _answers((429, wait), (200, {}), (429, wait))
    sleeps: list[float] = []
    assert g.run(PLACES, tmp_path, _wayback(handler, sleeps)) == 3
    assert calls == ["onetown.gov", "twotown.org", "twotown.org", "c.gov"]
    assert 30.0 in sleeps
    assert _summary(tmp_path)["places_read"] == 2


def test_three_refused_connections_in_a_row_stop(tmp_path):
    places = [g.Place(f"city_{i}", f"t{i}.gov") for i in range(6)]
    calls, sleeps = [], []

    def handler(request):
        calls.append(1)
        raise httpx.ConnectError("refused")

    assert g.run(places, tmp_path, _wayback(handler, sleeps)) == 3
    assert len(calls) == 3
    assert not [s for s in sleeps if s > g.DELAY]  # no cool-down and second run
    assert _summary(tmp_path)["places_failed"] == 2


def _home_line(monkeypatch, handler):
    from scrapers.net import direct

    monkeypatch.setattr(direct, "direct_interface", lambda: "home0")
    home = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(direct, "_direct_client", lambda iface, client, kw: home)


def test_a_failed_vpn_connection_gets_one_try_on_the_home_line(tmp_path, monkeypatch):
    seen = []

    def vpn(request):
        raise httpx.ConnectTimeout("timed out")

    def home(request):
        seen.append(request)
        return httpx.Response(200, json=[])

    _home_line(monkeypatch, home)
    assert g.run(PLACES, tmp_path, _wayback(vpn)) == 0
    assert _summary(tmp_path)["places_read"] == 3 and len(seen) == 3
    assert seen[0].headers["user-agent"].startswith("open-navigator/")


def test_a_home_line_that_fails_too_still_stops_the_run(tmp_path, monkeypatch):
    def refused(request):
        raise httpx.ConnectError("refused")

    _home_line(monkeypatch, refused)
    assert g.run(PLACES, tmp_path, _wayback(refused)) == 3


def test_a_403_is_never_asked_again_on_the_home_line(tmp_path, monkeypatch):
    seen = []
    _home_line(monkeypatch, lambda request: seen.append(1) or httpx.Response(200, json=[]))
    assert g.run(PLACES, tmp_path, _wayback(lambda request: httpx.Response(403))) == 3
    assert seen == []


def test_requests_are_spaced(tmp_path):
    sleeps: list[float] = []

    def handler(request):
        return httpx.Response(200, json=[])

    g.run(PLACES, tmp_path, _wayback(handler, sleeps))
    assert len(sleeps) == 2 and all(0 < s <= g.DELAY for s in sleeps)
    assert g.DELAY >= 2.5


def test_it_stops_cleanly_when_out_of_time(tmp_path):
    ticks = iter(range(0, 10_000, 40))

    def handler(request):
        return httpx.Response(200, json=[])

    assert g.run(PLACES, tmp_path, _wayback(handler), max_minutes=2, clock=lambda: next(ticks)) == 0
    summary = _summary(tmp_path)
    assert summary["places_not_reached"] > 0 and "out of time" in summary["stopped"]


def _places(tmp_path, *websites: str) -> list[g.Place]:
    path = tmp_path / "places.csv"
    rows = "".join(f"p{i},{w}\n" for i, w in enumerate(websites))
    path.write_text("jurisdiction_id,website_host\n" + rows, encoding="utf-8")
    return g.read_places(path)


@pytest.mark.parametrize(
    ("website", "host", "path"),
    [
        ("https://www.in.gov/towns/argos/", "in.gov", "/towns/argos/"),
        ("https://www.mass.gov/orgs/town-of-x", "mass.gov", "/orgs/town-of-x/"),
        ("townweb.com/townx/index.php", "townweb.com", "/townx/"),
        ("https://onetown.gov/index.html", "onetown.gov", ""),
        ("https://onetown.gov/Home", "onetown.gov", ""),
        ("onetown.gov/", "onetown.gov", ""),
    ],
)
def test_a_website_that_is_a_path_is_asked_about_by_that_path(tmp_path, website, host, path):
    assert _places(tmp_path, website) == [g.Place("p0", host, path)]


def test_a_shared_domain_with_no_path_is_left_out(tmp_path):
    assert _places(tmp_path, "https://www.in.gov/", "mass.gov", "townweb.com") == []


def test_two_places_on_one_host_are_kept_only_when_their_paths_differ(tmp_path):
    kept = _places(tmp_path, "in.gov/towns/argos/", "in.gov/towns/argosy/")
    assert [p.path for p in kept] == ["/towns/argos/", "/towns/argosy/"]
    # the whole domain would take in the other place's pages
    assert _places(tmp_path, "county.gov", "county.gov/city/") == [g.Place("p1", "county.gov", "/city/")]


def test_a_path_website_never_asks_for_the_whole_domain(tmp_path):
    seen = []

    def handler(request):
        seen.append(request.url.params)
        return httpx.Response(
            200,
            json=[
                HEADER,
                ["https://www.in.gov/towns/argos/2026-01-05-minutes.pdf", "20260106000000", "application/pdf"],
                ["https://www.in.gov/towns/argosy/minutes.pdf", "20260106000000", "application/pdf"],
                ["https://www.in.gov/sboa/files/2026-01-05-minutes.pdf", "20260106000000", "application/pdf"],
            ],
        )

    assert g.run([g.Place("town_1", "in.gov", "/towns/argos/")], tmp_path, _wayback(handler)) == 0
    assert seen[0]["url"] == "in.gov/towns/argos/" and seen[0]["matchType"] == "prefix"
    assert [r["original_url"] for r in _rows(tmp_path / "documents.csv")] == [
        "https://www.in.gov/towns/argos/2026-01-05-minutes.pdf"
    ]
    assert _rows(tmp_path / "places.csv")[0]["note"] == "only under /towns/argos/"


def test_pull_request_runs_stay_out_of_the_nightly_group():
    workflow = Path(__file__).parents[3] / ".github" / "workflows" / "ia-government-documents.yml"
    assert (
        "group: ia-local-news-wayback-${{ github.event_name == 'pull_request' && 'pull-request' || 'read' }}"
        in workflow.read_text(encoding="utf-8")
    )


def test_read_places_leaves_out_shared_and_missing_websites(tmp_path):
    path = tmp_path / "places.csv"
    path.write_text(
        "jurisdiction_id,website_host\n"
        "a,www.onetown.gov\n"
        "b,facebook.com\n"
        "c,\n"
        "d,county.gov\n"
        "e,county.gov\n",
        encoding="utf-8",
    )
    assert g.read_places(path) == [g.Place("a", "onetown.gov")]


def test_main_refuses_a_faster_pace_and_a_used_folder(tmp_path):
    assert g.main(["--places", "x.csv", "--out", str(tmp_path), "--delay", "1"]) == 2
    (tmp_path / "documents.csv").write_text("kept", encoding="utf-8")
    assert g.main(["--places", "x.csv", "--out", str(tmp_path)]) == 2
    assert (tmp_path / "documents.csv").read_text(encoding="utf-8") == "kept"


def test_the_committed_sample_is_40_places_with_their_own_hosts():
    places = g.read_places(SAMPLE)
    assert len(places) == 40 and len({p.jurisdiction_id for p in places}) == 40
    with SAMPLE.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == ["jurisdiction_id", "website_host"]
    assert all(own_website_host(r["website_host"]) == r["website_host"] for r in rows)
