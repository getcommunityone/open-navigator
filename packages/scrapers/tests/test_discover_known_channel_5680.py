"""Discover doesn't spend a search on a place whose channel the catalog already holds (#5680)."""

from __future__ import annotations

from typing import Any, Self

import pytest
from scrapers.youtube import catalog_channels
from scrapers.youtube import load_missing_county_channels as mod


class _Conn:
    def __init__(self) -> None:
        self.rolled_back = False

    def cursor(self, **_kwargs: Any) -> _Conn:
        return self

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def rollback(self) -> None:
        self.rolled_back = True


def _row(name: str, jid: str) -> dict[str, Any]:
    return {"jurisdiction_id": jid, "geoid": jid, "county_name": name, "entity": "cities", "website_url": ""}


def test_a_place_with_a_cataloged_channel_is_known(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{"jurisdiction_id": "acton_1"}, {"jurisdiction_id": None}]
    monkeypatch.setattr(catalog_channels, "catalog_only_channel_rows", lambda _cur: rows)
    assert mod.places_with_known_channel(_Conn()) == frozenset({"acton_1"})


def test_an_unreadable_catalog_leaves_every_place_in_the_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_cur: Any) -> list[dict[str, Any]]:
        raise RuntimeError("no such column")

    monkeypatch.setattr(catalog_channels, "catalog_only_channel_rows", broken)
    conn = _Conn()
    assert mod.places_with_known_channel(conn) == frozenset()
    assert conn.rolled_back  # the same connection is used again


@pytest.mark.parametrize("sites_only", [False, True])
def test_a_known_place_gets_no_website_read_and_no_search(monkeypatch: pytest.MonkeyPatch, sites_only: bool) -> None:
    rows = [{**_row("Acton", "acton_1"), "website_url": "https://a.gov"}, {**_row("Beta", "beta_2"), "website_url": "https://b.gov"}]
    monkeypatch.setattr(
        mod, "fetch_missing_jurisdictions", lambda *_a, entity, **_k: [dict(r) for r in rows] if entity == "cities" else []
    )
    left = mod.places_to_check(
        "ME", "postgresql://unused", entities=("cities",), skip_jids=frozenset({"acton_1"}), sites_only=sites_only
    )
    assert [r["county_name"] for r in left] == ["Beta"]


def _skip_jids_of_a_run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> frozenset[str]:
    """Run ``main`` with the database and the run itself replaced, and return the places it leaves out."""
    import api.batch_jobs.held_places as held
    from api.batch_jobs import cohorts

    seen: list[frozenset[str]] = []
    monkeypatch.setattr(mod.psycopg2, "connect", lambda *_a, **_k: _Conn())
    monkeypatch.setattr(held, "recent_meeting_jurisdiction_ids", lambda _conn: {"recent_9"})
    monkeypatch.setattr(cohorts, "cohort_jurisdiction_ids", lambda *_a: {"acton_1", "beta_2"})
    monkeypatch.setattr(catalog_channels, "catalog_only_channel_rows", lambda _cur: [{"jurisdiction_id": "acton_1"}])
    monkeypatch.setattr(mod.NameIndex, "load", lambda _conn: None)
    monkeypatch.setattr(mod, "PageProver", lambda *_a: None)
    monkeypatch.setattr(mod, "install_stop_handler", lambda: None)
    monkeypatch.setattr(mod, "wait_until_vpn_up", lambda *_a, **_k: None)
    monkeypatch.setattr(mod, "write_discover_action_required", lambda *_a, **_k: None)
    monkeypatch.setattr(mod.DiscoverIssueStats, "enable_autosave", lambda *_a, **_k: None)
    monkeypatch.setattr(mod, "places_to_check", lambda *_a, skip_jids, **_k: seen.append(skip_jids) or [])
    monkeypatch.setattr(mod, "discover_one_state", lambda *_a, skip_jids, **_k: seen.append(skip_jids) or 0)
    url = "postgresql://u@localhost:5433/open_navigator"
    monkeypatch.setattr("sys.argv", ["discover", "--states", "ME", "--database-url", url, *argv])
    assert mod.main() == 0
    assert seen and len(set(seen)) == 1
    return seen[0]


def test_a_run_leaves_out_recent_and_known_places(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _skip_jids_of_a_run(monkeypatch, "--order", "largest-first") == {"recent_9", "acton_1"}


def test_a_cohort_run_still_searches_known_places(monkeypatch: pytest.MonkeyPatch) -> None:
    # It looks for recent meetings, and there a channel on file can be the wrong one (#5079).
    assert _skip_jids_of_a_run(monkeypatch, "--cohort", "large_cities") == {"recent_9"}
