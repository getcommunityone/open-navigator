"""#2767: the league downloader reads a page a person saved through the save-a-page queue instead of fetching it.

No network: requests go to an httpx MockTransport that records them and answers 403.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
from scrapers.leagueofcities import download_league_city_directories as dl
from scrapers.state_directories import save_page_queue as q

BASE = "https://www.example-league-ks.org/"
HOME = """<html><head><title>Example League</title></head><body>
<nav><a href="https://www.example-league-ks.org/member-directory">Member Directory</a></nav>
</body></html>"""
NOW = datetime(2026, 12, 16, 3, 0, tzinfo=UTC)
REC = {"state_usps": "KS", "state_name": "Kansas", "league_organization": "Example League", "league_base_url": BASE}


def _client(seen: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(403, text="Forbidden")

    return httpx.Client(transport=httpx.MockTransport(handler))


def _crawl(client: httpx.Client, cache_usps: Path) -> dict:
    return dl.crawl_state_league(
        client, REC, timeout=1.0, max_pages=3, max_seeds=3, delay_min=0, delay_max=0, save_html=False,
        cache_usps=cache_usps, sitemap_extra=0, min_cities=1,
    )  # fmt: skip


def test_a_saved_homepage_is_read_not_fetched(tmp_path: Path) -> None:
    league = tmp_path / "leagueofcities"
    task = q.SavedPageTask(url=BASE, state_code="KS", kind="league", reason="league homepage: http 403")
    q.submit(task, HOME, league_dir=league, now=NOW)
    seen: list[str] = []
    out = _crawl(_client(seen), league / "KS")
    assert BASE not in seen  # the homepage came from the saved copy
    assert not any(e.startswith("homepage_http_") for e in out["errors"])
    assert out["pages"][0]["url"] == BASE and out["pages"][0]["http_status"] == 200
    # The directory link on the saved homepage was followed over the network, and refused.
    assert "https://www.example-league-ks.org/member-directory" in seen


def test_without_a_saved_page_the_homepage_is_fetched(tmp_path: Path) -> None:
    seen: list[str] = []
    cache_usps = tmp_path / "leagueofcities" / "KS"
    cache_usps.mkdir(parents=True)  # the downloader makes the state folder before it crawls
    out = _crawl(_client(seen), cache_usps)
    assert seen == [BASE]
    assert "homepage_http_403" in out["errors"]


def test_saved_pages_index_skips_missing_files_and_keeps_the_last_line(tmp_path: Path) -> None:
    saved = tmp_path / "KS" / "saved_pages"
    saved.mkdir(parents=True)
    (saved / "b.html").write_text("<html>b</html>")
    lines = [
        {"url": "https://a.example/", "file": "gone.html"},
        {"url": "https://b.example/", "file": "old.html"},
        {"url": "https://b.example/", "file": "b.html"},
        {"url": "https://c.example/", "file": "../../escape.html"},
    ]
    (saved / "index.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
    assert dl.saved_league_pages(tmp_path / "KS") == {"https://b.example/": saved / "b.html"}
