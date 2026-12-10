"""Tracker lead loader (#956): parsing and refusal handling. No network, no database."""

from __future__ import annotations

import json

import httpx
import pytest
from ingestion.data_centers import load_hearing_tracker_leads as mod


def test_datacenterfights_reads_only_the_meetings_list() -> None:
    body = json.dumps(
        {
            "projects": [{"id": "p1"}],
            "meetings": [
                {
                    "id": "avery-nc-2026-11-02",
                    "date": "2026-11-02",
                    "source": "https://averycountync.gov/x",
                },
                {"date": "2026-12-01"},  # no id: skipped
            ],
        }
    ).encode()
    rows = mod.parse_datacenterfights(body)
    assert [rid for rid, _ in rows] == ["avery-nc-2026-11-02"]
    assert rows[0][1]["source"] == "https://averycountync.gov/x"


def test_sitingradar_rows_keyed_by_item_id_with_bom() -> None:
    body = (
        "﻿item_id,state,jurisdiction,census_geoid,event_date,sectors,source_url\n"
        "54254,MI,Groveland Township,2612535640,2026-11-30,data_center,https://example.gov/n\n"
        ",MI,No id,,2026-12-01,data_center,\n"
    ).encode()
    rows = mod.parse_sitingradar(body)
    assert [rid for rid, _ in rows] == ["54254"]
    assert rows[0][1]["census_geoid"] == "2612535640"


class _Fetcher:
    def __init__(self, resp=None, err: Exception | None = None):
        self.resp, self.err, self.urls = resp, err, []

    def get(self, url):
        self.urls.append(url)
        if self.err:
            raise self.err
        return self.resp


def test_fetch_uses_the_published_file_and_raises_on_http_error() -> None:
    tracker = mod.TRACKERS["sitingradar"]
    ok = _Fetcher(httpx.Response(200, content=b"item_id,state\n1,OH\n"))
    assert mod.fetch_tracker(ok, tracker) == [("1", {"item_id": "1", "state": "OH"})]
    assert ok.urls == ["https://sitingradar.com/data/siting-radar-upcoming.csv"]
    with pytest.raises(RuntimeError, match="HTTP 503"):
        mod.fetch_tracker(_Fetcher(httpx.Response(503)), tracker)


def test_robots_refusal_propagates() -> None:
    with pytest.raises(PermissionError):
        mod.fetch_tracker(
            _Fetcher(err=PermissionError("robots.txt disallows")),
            mod.TRACKERS["datacenterfights"],
        )


def test_dry_run_needs_no_database(monkeypatch) -> None:
    monkeypatch.setattr(mod, "fetch_tracker", lambda f, t: [("1", {})])
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    assert mod.main(["--dry-run"]) == 0
    assert mod.main([]) == 2  # a real run needs the dev / local DSN


ATLAS_PAGE = (
    '<ol class="hr-list"><li class="hr-item" id="hearing:limerick:cu2603-20261210">'
    '<time datetime="2026-12-10"><b>December 10</b><small>2026</small></time><div>'
    '<span class="hr-kind">Meeting · scheduled · 7:00 PM, local time as listed</span>'
    '<a class="hr-name" href="https://www.limerickpa.org/437/Conditional-Use-Hearings">Limerick Town Center '
    "data center planning commission appearance</a>"
    '<p class="hr-where">Limerick Township, Montgomery County, Pennsylvania</p><p>Summary text.</p>'
    '<div class="sources"><a class="src" href="https://www.limerickpa.org/437/Conditional-Use-Hearings">'
    "www.limerickpa.org</a></div></div></li>"
    '<li class="hr-item"><time datetime="2026-10-20"><b>October 20</b></time><div>'
    '<span class="hr-kind">Decision</span>'
    '<a class="hr-name" href="/georgia/#cyrusone-project-peach-palmetto-ga">Project Peach</a>'
    '<p class="hr-where">Palmetto, Georgia</p><p>Recap.</p>'
    '<div class="sources"><a class="src" href="https://www.coweta.ga.us/m/newsflash/Home/Detail/53">'
    "www.coweta.ga.us</a></div></div></li>"
    '<li class="hr-item" id="hearing:iurc"><time datetime="2027-03-11"></time><div>'
    '<span class="hr-kind">Hearing</span><a class="hr-name" href="https://www.in.gov/iurc/x.pdf">IURC rehearing</a>'
    '<p class="hr-where">Indiana</p><div class="sources"><a class="src" href="https://www.in.gov/iurc/x.pdf">'
    "in.gov</a></div></div></li></ol>"
).encode()


def test_datacentersatlas_parses_upcoming_recent_and_statewide_items() -> None:
    rows = dict(mod.parse_datacentersatlas(ATLAS_PAGE))
    assert len(rows) == 3
    up = rows["hearing:limerick:cu2603-20261210"]
    assert up["date"] == "2026-12-10"
    assert (up["place"], up["state"], up["state_code"]) == (
        "Limerick Township",
        "Pennsylvania",
        "PA",
    )
    assert up["source_url"] == "https://www.limerickpa.org/437/Conditional-Use-Hearings"
    assert up["kind"].startswith("Meeting")
    # the recent list has no ids: keyed by a stable hash; the Atlas link is made absolute
    (recent_id,) = [k for k in rows if k.startswith("h-")]
    recent = rows[recent_id]
    assert (recent["place"], recent["state_code"]) == ("Palmetto", "GA")
    assert recent["source_url"] == "https://www.coweta.ga.us/m/newsflash/Home/Detail/53"
    assert (
        recent["atlas_url"]
        == "https://datacentersatlas.com/georgia/#cyrusone-project-peach-palmetto-ga"
    )
    # a statewide item names no local place
    assert rows["hearing:iurc"]["place"] is None
    assert rows["hearing:iurc"]["state_code"] == "IN"


def test_datacentersatlas_recent_ids_are_stable() -> None:
    a = [k for k, _ in mod.parse_datacentersatlas(ATLAS_PAGE)]
    b = [k for k, _ in mod.parse_datacentersatlas(ATLAS_PAGE)]
    assert a == b


CHALLENGE = httpx.Response(
    403,
    headers={"content-type": "text/html"},
    content=b"<title>Just a moment...</title>",
)


def test_atlas_bot_check_gets_one_home_line_request() -> None:
    tracker = mod.TRACKERS["datacentersatlas"]
    calls: list[str] = []

    def home(url: str) -> httpx.Response:
        calls.append(url)
        return httpx.Response(
            200, headers={"content-type": "text/html"}, content=ATLAS_PAGE
        )

    rows = mod.fetch_tracker(_Fetcher(CHALLENGE), tracker, home_get=home)
    assert len(rows) == 3 and calls == ["https://datacentersatlas.com/hearings/"]
    # robots.txt itself behind the bot check: PoliteFetcher refuses, the home line is tried once
    rows = mod.fetch_tracker(
        _Fetcher(err=PermissionError("robots")), tracker, home_get=home
    )
    assert len(rows) == 3 and len(calls) == 2


def test_atlas_stops_when_the_home_line_also_gets_a_bot_check() -> None:
    tracker = mod.TRACKERS["datacentersatlas"]
    with pytest.raises(RuntimeError, match="bot check from the home line"):
        mod.fetch_tracker(_Fetcher(CHALLENGE), tracker, home_get=lambda url: CHALLENGE)


def test_cc_by_trackers_never_use_the_home_line() -> None:
    tracker = mod.TRACKERS["sitingradar"]
    with pytest.raises(PermissionError):
        mod.fetch_tracker(
            _Fetcher(err=PermissionError("robots")),
            tracker,
            home_get=lambda url: CHALLENGE,
        )
