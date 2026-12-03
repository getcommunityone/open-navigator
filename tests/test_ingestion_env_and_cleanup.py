"""Offline tests for Problem 10: DB env resolution, UTC datetimes, and dead code removal."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from ingestion.openstates import sync_persons_to_bronze as sync_mod
from ingestion.publication.gold.create_nonprofits_gold_tables import NonprofitGoldTableCreator
from scrapers.wikidata import wikidata_integration as wiki_mod


def test_sync_persons_target_db_resolution_priority_and_normalization(monkeypatch):
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    assert sync_mod._resolve_target_db_url() == ""

    # Prod Neon and DATABASE_URL are never used by this bronze writer (#1614, #1627).
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.example/nav")
    monkeypatch.setenv("NEON_DATABASE_URL", "postgres://u:p@neon.example/nav")
    assert sync_mod._resolve_target_db_url() == ""

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgres://dev@localhost/nav")
    assert sync_mod._resolve_target_db_url() == "postgresql://dev@localhost/nav"

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgres://primary@localhost:5433/nav")
    assert sync_mod._resolve_target_db_url() == "postgresql://primary@localhost:5433/nav"


def test_sync_persons_main_refuses_prod_neon_only(monkeypatch):
    """With only the prod Neon variable set, the writer exits 2 and never connects."""
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", "postgres://os@localhost/os")
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgres://prod@neon.example/nav")

    def _no_connect(_dsn):
        raise AssertionError("must not connect when only prod Neon is configured")

    monkeypatch.setattr(sync_mod.psycopg2, "connect", _no_connect)

    assert sync_mod.main(["--dry-run"]) == 2


def test_sync_persons_main_dev_target_runs_and_logs_host_without_credentials(monkeypatch, caplog):
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", "postgres://os@localhost/os")
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://u:secretpw@localhost:5433/open_navigator")

    class _FakeConn:
        def close(self):
            pass

    monkeypatch.setattr(sync_mod.psycopg2, "connect", lambda _dsn: _FakeConn())
    monkeypatch.setattr(sync_mod, "fetch_persons", lambda _conn, _states: [])

    with caplog.at_level("INFO"):
        assert sync_mod.main(["--dry-run"]) == 0
    assert "localhost:5433/open_navigator" in caplog.text
    assert "secretpw" not in caplog.text


def test_sync_persons_main_returns_2_when_no_target_db_set(monkeypatch):
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", "postgresql://os@localhost/os")
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    assert sync_mod.main(["--dry-run"]) == 2


def test_wikidata_integration_has_no_dead_scripts_discovery_or_utcnow():
    root = Path(__file__).resolve().parents[1]
    text = (root / "packages/scrapers/src/scrapers/wikidata/wikidata_integration.py").read_text(
        encoding="utf-8"
    )
    assert "scripts.discovery" not in text
    assert "utcnow" not in text
    assert "from scrapers.wikidata.wikidata_integration import WikidataQuery" in (wiki_mod.__doc__ or "")


@pytest.mark.asyncio
async def test_wikidata_query_stamps_timezone_aware_utc_fetched_at(monkeypatch, tmp_path):
    wq = wiki_mod.WikidataQuery(cache_dir=str(tmp_path / "wikidata_cache"))

    async def _fake_sparql(_sparql: str):
        return [
            {
                "person": "http://www.wikidata.org/entity/Q1",
                "personLabel": "Jane Doe",
                "board": "http://www.wikidata.org/entity/Q2",
                "boardLabel": "Test Board",
            }
        ]

    monkeypatch.setattr(wq, "execute_sparql", _fake_sparql)
    results = await wq.find_school_board_members(state="Alabama")
    assert len(results) == 1
    parsed = datetime.fromisoformat(results[0]["fetched_at"])
    assert parsed.tzinfo is not None


def test_nonprofits_gold_tables_removed_dead_irs_bmf_branch(tmp_path):
    root = Path(__file__).resolve().parents[1]
    text = (
        root / "packages/ingestion/src/ingestion/publication/gold/create_nonprofits_gold_tables.py"
    ).read_text(encoding="utf-8")
    assert "scripts.discovery.irs_bmf_ingestion" not in text
    assert "IRSBMFIngestion" not in text

    creator = NonprofitGoldTableCreator(
        cache_dir=str(tmp_path / "cache"),
        bronze_dir=str(tmp_path / "bronze"),
        gold_dir=str(tmp_path / "gold"),
    )
    assert not hasattr(creator, "irs")
    with pytest.raises(RuntimeError, match="use_irs_data=False"):
        creator.discover_nonprofits_from_irs(states=["MA"])
