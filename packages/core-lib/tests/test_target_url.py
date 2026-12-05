"""Unit tests for safe writer database target resolution (#1627)."""

from __future__ import annotations

from pathlib import Path

import pytest
from core_lib.db import dsn_host, resolve_target_database_url

_ALL_DB_VARS = (
    "OPEN_NAVIGATOR_DATABASE_URL",
    "NEON_DATABASE_URL_DEV",
    "NEON_DATABASE_URL",
    "NEON_DATABASE_URL_PROD",
    "DATABASE_URL",
    "BRONZE_DATABASE_URL",
)


def _clear_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in _ALL_DB_VARS:
        monkeypatch.delenv(var, raising=False)


def test_dev_never_falls_back_to_prod_or_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:secret@prod.neon.example/nav")
    monkeypatch.setenv("NEON_DATABASE_URL_PROD", "postgresql://u:secret@prod.neon.example/nav")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:secret@other.example/nav")

    with pytest.raises(RuntimeError, match="OPEN_NAVIGATOR_DATABASE_URL"):
        resolve_target_database_url()

    with pytest.raises(RuntimeError, match="NEON_DATABASE_URL_DEV"):
        resolve_target_database_url("dev")


def test_dev_priority_prefers_open_navigator_then_neon_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@prod.neon.example/nav")

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost:5433/open_navigator")
    assert resolve_target_database_url() == "postgresql://dev@localhost:5433/open_navigator"

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://explicit@localhost:5433/dev_db")
    assert resolve_target_database_url() == "postgresql://explicit@localhost:5433/dev_db"


def test_prod_requires_explicit_target_and_prod_env(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost:5433/open_navigator")

    with pytest.raises(RuntimeError, match="--target prod"):
        resolve_target_database_url("prod")

    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@prod.neon.example/nav")
    assert resolve_target_database_url("prod") == "postgresql://u:p@prod.neon.example/nav"

    monkeypatch.setenv("NEON_DATABASE_URL_PROD", "postgresql://u:p@prod-explicit.neon.example/nav")
    assert resolve_target_database_url("prod") == "postgresql://u:p@prod-explicit.neon.example/nav"


def test_invalid_target_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    with pytest.raises(ValueError, match="unknown target"):
        resolve_target_database_url("staging")  # type: ignore[arg-type]


def test_dsn_host_strips_credentials() -> None:
    assert dsn_host("postgresql://user:supersecret@ep-dev.neon.tech:5432/open_navigator") == (
        "ep-dev.neon.tech:5432/open_navigator"
    )
    assert dsn_host("postgresql://user:supersecret@localhost:5433/open_navigator") == (
        "localhost:5433/open_navigator"
    )
    assert "supersecret" not in dsn_host("postgresql://user:supersecret@db.example/nav")
    # libpq key=value DSN must never echo password or user tokens.
    kv_host = dsn_host("host=prod.neon.tech port=5432 user=admin password=supersecret dbname=nav")
    assert kv_host == "prod.neon.tech:5432/nav"
    assert "supersecret" not in kv_host
    assert "admin" not in kv_host


def test_load_tiger_funcstat_uses_resolved_target_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """#1627: load_tiger_funcstat.run() builds its async engine from resolve_target_database_url(target)."""
    import asyncio
    from contextlib import asynccontextmanager

    from ingestion.census import load_tiger_funcstat as mod

    _clear_db_env(monkeypatch)
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://u:p@dev.example:5433/nav")
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@prod.example:5432/nav")

    seen_urls: list[str] = []

    class _FakeEngine:
        async def dispose(self) -> None:
            pass

    @asynccontextmanager
    async def _fake_session():
        yield object()

    def _fake_create_engine(url: str, **_kw):
        seen_urls.append(url)
        return _FakeEngine()

    async def _noop(*_a, **_kw) -> int:
        return 0

    monkeypatch.setattr(mod, "create_async_engine", _fake_create_engine)
    monkeypatch.setattr(mod, "async_sessionmaker", lambda *_a, **_kw: _fake_session)
    monkeypatch.setattr(mod, "_ensure_columns", _noop)
    monkeypatch.setattr(mod, "_apply_csv", _noop)

    asyncio.run(mod.run(dry_run=True, target="dev"))
    asyncio.run(mod.run(dry_run=True, target="prod"))

    assert seen_urls == [
        "postgresql+asyncpg://u:p@dev.example:5433/nav",
        "postgresql+asyncpg://u:p@prod.example:5432/nav",
    ]


def test_youtube_writer_loaders_refuse_prod_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """#1627: the four YouTube writer loaders never fall back to NEON_DATABASE_URL under dev."""
    from scrapers.youtube import (
        load_missing_county_channels,
        load_youtube_channels_bronze,
        load_youtube_events_to_postgres,
        sync_bronze_youtube_from_localview,
    )

    _clear_db_env(monkeypatch)
    monkeypatch.setattr(load_youtube_channels_bronze, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr(sync_bronze_youtube_from_localview, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr(load_missing_county_channels, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@prod.neon.example/nav")

    with pytest.raises(RuntimeError):
        load_youtube_channels_bronze._resolve_database_url()
    with pytest.raises(RuntimeError):
        load_youtube_events_to_postgres.resolve_loader_database_url()
    with pytest.raises(RuntimeError):
        sync_bronze_youtube_from_localview._database_url()
    with pytest.raises(RuntimeError):
        load_missing_county_channels.resolve_database_url(None)

    # Explicit target="prod" resolves NEON_DATABASE_URL.
    assert (
        load_youtube_events_to_postgres.resolve_loader_database_url("prod")
        == "postgresql://u:p@prod.neon.example/nav"
    )


def test_accessibility_writers_refuse_prod_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """#1627: accessibility DB helpers delegate to resolve_target_database_url and never fall back to prod."""
    accessibility_src = Path(__file__).resolve().parents[2] / "accessibility" / "src"
    monkeypatch.syspath_prepend(str(accessibility_src))
    from accessibility import (
        export_urls,
        persist_lighthouse_results,
        persist_results,
        persist_verapdf_results,
    )

    _clear_db_env(monkeypatch)
    for mod in (export_urls, persist_lighthouse_results, persist_results, persist_verapdf_results):
        monkeypatch.setattr(mod, "_load_dotenv", lambda: None)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@prod.neon.example/nav")

    with pytest.raises(RuntimeError):
        export_urls._resolve_database_url()
    with pytest.raises(RuntimeError):
        persist_lighthouse_results._resolve_database_url()
    with pytest.raises(RuntimeError):
        persist_results._resolve_database_url()
    with pytest.raises(RuntimeError):
        persist_verapdf_results._db_url()

    assert persist_results._resolve_database_url("prod") == "postgresql://u:p@prod.neon.example/nav"
