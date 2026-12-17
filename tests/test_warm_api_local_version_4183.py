"""#4183: `hosting.warm_api` without an admin secret must not warm answers cached before a rebuild.

Against a local API it moves the version through the stamp file the API reads on every request; against any other API
it logs a WARNING naming `API_CACHE_ADMIN_SECRET`. Offline: a FastAPI test app, a temp stamp file, no network.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Self

import pytest
from core_lib.http.response_cache import ResponseCacheConfig, ResponseCacheMiddleware
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hosting import warm_api
from loguru import logger

from api import data_version as dv


def _app(tmp_path: Path, stamp: Path, data: dict[str, int]) -> FastAPI:
    app = FastAPI()

    @app.get("/api/topics/license-plate-readers/question-readings")
    async def readings() -> dict[str, int]:
        return {"for": data["for"]}

    cfg = ResponseCacheConfig(
        enabled=True,
        prefixes=("/api/topics",),
        ttl_s=60.0,
        versioned_ttl_s=21600.0,
        shared_dir=str(tmp_path / "shared"),
        shared_max_mb=16.0,
    )
    app.add_middleware(
        ResponseCacheMiddleware,
        config=cfg,
        initial_version=dv.boot_data_version(stamp),
        stamp_file=stamp,
    )
    return app


def test_warm_api_without_secret_on_localhost_serves_rebuilt_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stamp = tmp_path / "data_version.txt"
    stamp.write_text("v2", encoding="utf-8")
    monkeypatch.delenv("API_CACHE_ADMIN_SECRET", raising=False)
    monkeypatch.setenv("API_DATA_VERSION_FILE", str(stamp))
    data = {"for": 10}
    client = TestClient(_app(tmp_path, stamp, data))
    path = "/api/topics/license-plate-readers/question-readings"

    assert client.get(path).json() == {"for": 10}
    assert client.get(path).headers["x-cache"] == "HIT"

    data["for"] = 190  # the dbt rebuild

    class _Resp:
        def __init__(self, status: int) -> None:
            self.status = status

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b""

    def local_get(req: Any, timeout: float = 0) -> _Resp:
        # Only the warm GETs reach "localhost": no POST without a secret.
        assert req.get_method() == "GET" and req.full_url.startswith(
            "http://localhost:8001/"
        )
        return _Resp(
            client.get(req.full_url.removeprefix("http://localhost:8001")).status_code
        )

    monkeypatch.setattr(warm_api, "warm_paths", lambda: [path])
    monkeypatch.setattr(warm_api.urllib.request, "urlopen", local_get)
    assert warm_api.main(["--base-url", "http://localhost:8001"]) == 0

    assert stamp.read_text(encoding="utf-8").strip() != "v2"
    assert client.get(path).json() == {"for": 190}


def _no_network(*args: object, **kwargs: object) -> None:
    raise AssertionError("no network call without a secret")


def test_warm_api_without_secret_on_a_remote_api_warns_naming_the_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stamp = tmp_path / "data_version.txt"
    stamp.write_text("v2", encoding="utf-8")
    monkeypatch.delenv("API_CACHE_ADMIN_SECRET", raising=False)
    monkeypatch.setenv("API_DATA_VERSION_FILE", str(stamp))
    monkeypatch.setattr(warm_api.urllib.request, "urlopen", _no_network)
    seen: list[str] = []
    sink = logger.add(
        lambda m: seen.append(m), level="WARNING", format="{level} {message}"
    )
    try:
        moved = warm_api.move_cache_version("https://api.example.org", None)
    finally:
        logger.remove(sink)
    assert moved is False
    assert (
        stamp.read_text(encoding="utf-8") == "v2"
    )  # a remote API's stamp is not on this machine
    assert any(m.startswith("WARNING") and "API_CACHE_ADMIN_SECRET" in m for m in seen)


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"API_RESPONSE_CACHE_SHARED_DIR": "/srv/cache"},
        {"API_RESPONSE_CACHE_SHARED_DIR": ""},
        {
            "API_DATA_VERSION_FILE": "/srv/stamp.txt",
            "API_RESPONSE_CACHE_SHARED_DIR": "/srv/cache",
        },
    ],
)
def test_local_stamp_path_matches_the_api(
    env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for k in ("API_DATA_VERSION_FILE", "API_RESPONSE_CACHE_SHARED_DIR"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    api_path = dv.version_stamp_file(
        ResponseCacheConfig.from_env("API", prefixes=("/api",)).shared_dir
    )
    assert warm_api.local_stamp_file() == api_path
