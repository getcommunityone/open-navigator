"""#5051: a finished VidNavigator search counts as a search, and places with recent meetings are never searched."""

from __future__ import annotations

import asyncio
from typing import Any, Self

import pytest
from scrapers.youtube import load_missing_county_channels as mod


def _place(name: str) -> dict[str, Any]:
    return {
        "jurisdiction_id": f"{name.lower()}_1",
        "geoid": name[:2].upper(),
        "county_name": name,
        "entity": "cities",
        "jurisdiction_type": "city",
        "website_url": "",
        "scraped_youtube_channels": [],
        "site_checked_at": None,
    }


def _fake_discovery(*, vidnav_answers: bool) -> type:
    class FakeDiscovery:
        def __init__(self) -> None:
            self.api_calls_skipped = 0
            self.vidnav_searches_finished = 0

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_a: object) -> None:
            return None

        async def discover_channels(self, **_kw: Any) -> list[dict[str, Any]]:
            # Every Google key is out of searches; VidNavigator searched (or failed) and kept nothing.
            self.api_calls_skipped += 1
            if vidnav_answers:
                self.vidnav_searches_finished += 1
            return []

    return FakeDiscovery


@pytest.mark.parametrize(("vidnav_answers", "stamped"), [(True, ["Alpha"]), (False, [])])
def test_vidnavigator_search_that_answered_marks_the_place_searched(
    monkeypatch: pytest.MonkeyPatch, vidnav_answers: bool, stamped: list[str]
) -> None:
    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", _fake_discovery(vidnav_answers=vidnav_answers))
    checked: list[str] = []
    asyncio.run(
        mod.discover_channels(
            [_place("Alpha")],
            "AL",
            recheck_after_days=60,
            on_checked=lambda row: checked.append(row["county_name"]),
            on_site_checked=lambda _row: None,
        )
    )
    assert checked == stamped


def test_places_with_recent_meetings_are_left_out_of_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [_place("Alpha"), _place("Beta")]
    monkeypatch.setattr(mod, "fetch_missing_jurisdictions", lambda *_a, **_k: [dict(r) for r in rows])
    seen: list[str] = []

    async def fake_discover(missing: list[dict[str, Any]], *_a: Any, **_k: Any) -> list[dict[str, Any]]:
        seen.extend(r["county_name"] for r in missing)
        return []

    monkeypatch.setattr(mod, "discover_channels", fake_discover)
    monkeypatch.setattr(mod.psycopg2, "connect", lambda *_a, **_k: (_ for _ in ()).throw(OSError("no db")))
    monkeypatch.setattr(mod, "write_csv", lambda *_a, **_k: None)
    mod.discover_one_state(
        "AL",
        "postgresql://unused",
        output="/tmp/unused.csv",
        multi=False,
        skip_homepage_scrape=False,
        entities=("cities",),
        skip_jids=frozenset({"alpha_1"}),
    )
    assert seen == ["Beta"]
