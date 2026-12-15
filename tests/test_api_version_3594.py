"""GET /api/version reports the release the deploy baked in, never a made-up number (#3594)."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    import api.routes.version as version_routes

    async def fake_data_version() -> str:
        return "abc123hash"

    monkeypatch.setattr(version_routes, "served_data_version", fake_data_version)
    app = FastAPI()
    app.include_router(version_routes.router, prefix="/api")
    return TestClient(app)


def test_version_from_baked_env(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_VERSION", "v1.0.0")
    monkeypatch.setenv("APP_COMMIT", "abc1234")
    r = client.get("/api/version")
    assert r.status_code == 200
    assert r.json() == {"version": "v1.0.0", "commit": "abc1234", "data_version": "abc123hash"}


def test_unbaked_build_says_dev_and_null_commit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.setenv("APP_COMMIT", "  ")
    body = client.get("/api/version").json()
    assert body["version"] == "dev"
    assert body["commit"] is None


def test_unreadable_data_version_is_null(monkeypatch: pytest.MonkeyPatch) -> None:
    import api.routes.version as version_routes

    async def none_version() -> None:
        return None

    monkeypatch.setattr(version_routes, "served_data_version", none_version)
    app = FastAPI()
    app.include_router(version_routes.router, prefix="/api")
    assert TestClient(app).get("/api/version").json()["data_version"] is None


def test_app_version_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.version import app_commit, app_version

    monkeypatch.setenv("APP_VERSION", " v1.0.0-rc.1 ")
    assert app_version() == "v1.0.0-rc.1"
    monkeypatch.setenv("APP_VERSION", "")
    assert app_version() == "dev"
    monkeypatch.delenv("APP_COMMIT", raising=False)
    assert app_commit() is None


def test_both_apps_serve_version_and_no_hard_coded_number() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for name in ("main.py", "app.py"):
        src = (root / "api" / name).read_text()
        assert "version_routes.router" in src, f"api/{name} must register GET /api/version"
        assert 'version="1.0.0"' not in src and 'version="2.0.0"' not in src
        assert '"version": "1.0.0"' not in src


def test_main_health_reports_app_version(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/version" in paths
    monkeypatch.setenv("APP_VERSION", "v9.9.9-test")
    c = TestClient(app)
    assert c.get("/api/health").json()["version"] == "v9.9.9-test"
    assert c.get("/health").json()["version"] == "v9.9.9-test"
