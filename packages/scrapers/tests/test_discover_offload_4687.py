"""Unit tests for scrapers.youtube.discover_offload (#4687). Zero network, zero database."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scrapers.youtube import discover_offload as mod


def test_assign_worker_is_deterministic_per_host_and_keeps_youtube_local() -> None:
    a = mod.assign_worker("https://www.example.gov/page1", azure_share=0.5)
    b = mod.assign_worker("http://example.gov/page2", azure_share=0.5)
    assert a == b
    assert a in ("azure", "local")
    assert mod.assign_worker("https://www.youtube.com/@CityOfTest", azure_share=1.0) == "local"
    assert mod.assign_worker("https://youtu.be/abcdefghijk", azure_share=1.0) == "local"
    assert mod.assign_worker("123 main st", azure_share=1.0) == "local"
    assert mod.assign_worker("", azure_share=1.0) == "local"
    assert mod.assign_worker("https://example.gov", azure_share=0.0) == "local"
    assert mod.assign_worker("https://example.gov", azure_share=1.0) == "azure"


def test_export_and_import_round_trip_filters_invalid_and_stops(tmp_path: Path) -> None:
    now = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)
    todo_path = tmp_path / "todo" / "batch-001.jsonl"
    places = [
        {"jurisdiction_id": "a_1", "entity": "cities", "state_code": "AL", "geoid": "1", "website_url": "https://a.example.gov"},
        {"jurisdiction_id": "yt_2", "entity": "cities", "state_code": "AL", "geoid": "2", "website_url": "https://youtube.com/@x"},
        {"jurisdiction_id": "", "entity": "cities", "state_code": "AL", "geoid": "3", "website_url": "https://bad.example.gov"},
    ]
    exp = mod.export_todo_jsonl(places, todo_path, lease_seconds=3600, azure_share=1.0, now=now)
    assert exp.exported == 1 and exp.kept_local == 1 and exp.skipped_invalid == 1

    todo_rows = [json.loads(line) for line in todo_path.read_text(encoding="utf-8").splitlines()]
    assert todo_rows[0]["host"] == "a.example.gov"
    assert todo_rows[0]["lease_until"] == (now + timedelta(seconds=3600)).isoformat()

    done_path = tmp_path / "done" / "batch-001.jsonl"
    done_path.parent.mkdir(parents=True)
    done_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "jurisdiction_id": "a_1",
                        "entity": "cities",
                        "state_code": "AL",
                        "geoid": "1",
                        "youtube_links": [
                            "https://www.youtube.com/@TestCity",
                            "http://www.youtube.com/@Insecure",
                            "https://evil.example/not-youtube",
                        ],
                        "outcome": "ok",
                        "read_at": "2026-12-19T06:10:00Z",
                    }
                ),
                json.dumps(
                    {
                        "jurisdiction_id": "b_2",
                        "entity": "counties",
                        "state_code": "GA",
                        "geoid": "2",
                        "youtube_links": [],
                        "outcome": "rate_limited_429",
                        "read_at": "2026-12-19T06:11:00Z",
                    }
                ),
                json.dumps(
                    {
                        "jurisdiction_id": "c_3",
                        "entity": "cities",
                        "outcome": "bogus",
                        "read_at": "2026-12-19T06:12:00Z",
                    }
                ),
                "{not-json",
            ]
        ),
        encoding="utf-8",
    )
    checked: list[str] = []
    linked: list[tuple[str, list[str]]] = []
    imp = mod.import_done_jsonl(
        done_path,
        on_site_checked=lambda r: checked.append(r["jurisdiction_id"]),
        on_links=lambda r, links: linked.append((r["jurisdiction_id"], links)),
    )
    assert imp.imported == 2 and imp.with_links == 1 and imp.stopped == 1 and imp.skipped_invalid == 2
    assert checked == ["a_1"]  # rate_limited_429 is NOT stamped site_checked_at
    assert linked == [("a_1", ["https://www.youtube.com/@TestCity"])]


def test_expired_leases_returns_only_unfinished_expired_rows() -> None:
    now = datetime(2026, 12, 19, 8, 0, tzinfo=UTC)
    todo = [
        {"jurisdiction_id": "done_1", "lease_until": "2026-12-19T07:00:00+00:00"},
        {"jurisdiction_id": "expired_2", "lease_until": "2026-12-19T07:30:00+00:00"},
        {"jurisdiction_id": "active_3", "lease_until": "2026-12-19T09:00:00+00:00"},
    ]
    done = [{"jurisdiction_id": "done_1"}]
    assert [r["jurisdiction_id"] for r in mod.expired_leases(todo, done, now=now)] == ["expired_2"]


def test_cli_export_and_import_dry_run(tmp_path: Path, capsys) -> None:
    inp = tmp_path / "places.json"
    todo = tmp_path / "todo.jsonl"
    inp.write_text(
        json.dumps([{"jurisdiction_id": "x_1", "entity": "cities", "state_code": "TX", "geoid": "1", "website_url": "https://x.example.gov"}]),
        encoding="utf-8",
    )
    assert mod.main(["export", "--input", str(inp), "--out", str(todo), "--azure-share", "1.0"]) == 0
    assert "exported=1" in capsys.readouterr().out
    done = tmp_path / "done.jsonl"
    done.write_text(
        json.dumps({"jurisdiction_id": "x_1", "entity": "cities", "state_code": "TX", "geoid": "1", "youtube_links": [], "outcome": "no_links", "read_at": "2026-12-19T06:20:00Z"}),
        encoding="utf-8",
    )
    assert mod.main(["import", "--input", str(done)]) == 0
    assert "imported=1" in capsys.readouterr().out


def test_load_active_leased_hosts_skips_expired_and_youtube(tmp_path: Path) -> None:
    now = datetime(2026, 12, 19, 8, 0, tzinfo=UTC)
    todo = tmp_path / "batch.jsonl"
    todo.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "website_url": "https://active.example.gov",
                        "host": "www.active.example.gov",
                        "lease_until": "2026-12-19T09:00:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "website_url": "https://expired.example.gov",
                        "host": "expired.example.gov",
                        "lease_until": "2026-12-19T07:00:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "website_url": "https://www.youtube.com/@city",
                        "host": "youtube.com",
                        "lease_until": "2026-12-19T09:00:00+00:00",
                    }
                ),
                "not-json",
            ]
        ),
        encoding="utf-8",
    )
    assert mod.load_active_leased_hosts([todo, tmp_path / "missing.jsonl"], now=now) == frozenset(
        {"active.example.gov"}
    )


def test_site_search_stops_on_first_transport_timeout(monkeypatch) -> None:
    import asyncio

    import httpx
    from scrapers.youtube import youtube_channel_discovery as ycd

    disc = ycd.YouTubeChannelDiscovery.__new__(ycd.YouTubeChannelDiscovery)
    disc.client = object()
    disc._SITE_SEARCH_QUERIES = ("youtube meeting",)

    calls: list[str] = []

    async def fake_fetch_page(_url: str):
        return "<html><body>Welcome</body></html>", ""

    async def fake_get(_client, url: str):
        calls.append(url)
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(disc, "_fetch_page_html", fake_fetch_page)
    monkeypatch.setattr(ycd, "async_get_town_site", fake_get)

    channels, err = asyncio.run(disc._read_site_links("https://slowtown.example.gov", set()))
    assert channels == []
    assert err == ""
    assert len(calls) == 1

