"""Answers saved on disk by the old code are not served after an update (#6001)."""

import asyncio
import json
from pathlib import Path

from api.version import code_fingerprint
from core_lib.http.response_cache import ResponseCacheConfig, ResponseCacheMiddleware


def _ask(tmp_path: Path, answer: dict, code: str | None, data: str = "data-1") -> tuple[dict, str]:
    """One request to an API that has just started: nothing in memory, only what is saved on disk."""

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": json.dumps(answer).encode()})

    config = ResponseCacheConfig(prefixes=("/api/reels",), shared_dir=str(tmp_path / "saved"))
    cache = ResponseCacheMiddleware(app, config, initial_version=data, code_version=code)
    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {"type": "http", "method": "GET", "path": "/api/reels", "query_string": b"place=x", "headers": []}
    asyncio.run(cache(scope, receive, send))
    return json.loads(b"".join(m.get("body", b"") for m in sent)), dict(sent[0]["headers"])[b"x-cache"].decode()


def test_the_new_code_never_serves_the_old_codes_answer(tmp_path):
    assert _ask(tmp_path, {"n": 1}, "old") == ({"n": 1}, "MISS")
    assert _ask(tmp_path, {"n": 1, "link": "a"}, "new") == ({"n": 1, "link": "a"}, "MISS")


def test_workers_of_the_same_code_share_saved_answers(tmp_path):
    _ask(tmp_path, {"n": 1}, "same")
    assert _ask(tmp_path, {"n": 2}, "same") == ({"n": 1}, "SHARED")


def test_new_data_still_drops_the_answer(tmp_path):
    _ask(tmp_path, {"n": 1}, "same")
    assert _ask(tmp_path, {"n": 2}, "same", data="data-2") == ({"n": 2}, "MISS")


def test_the_code_version_changes_with_a_file_the_api_runs(tmp_path):
    route = tmp_path / "api" / "routes" / "reels.py"
    library = tmp_path / "packages" / "core-lib" / "src" / "core_lib" / "x.py"
    for path in (route, library):
        path.parent.mkdir(parents=True)
        path.write_text("a = 1\n")
    first = code_fingerprint(tmp_path)
    assert code_fingerprint(tmp_path) == first
    route.touch()
    assert code_fingerprint(tmp_path) == first
    route.write_text("a = 2\n")
    second = code_fingerprint(tmp_path)
    library.write_text("b = 2\n")
    assert len({first, second, code_fingerprint(tmp_path)}) == 3


def test_the_api_files_its_answers_under_its_code():
    from api.main import app

    caches = [m for m in app.user_middleware if m.cls is ResponseCacheMiddleware]
    assert [m.kwargs["code_version"] for m in caches] == [code_fingerprint()]
