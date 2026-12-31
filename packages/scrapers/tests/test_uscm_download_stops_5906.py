"""#5906: the mayors download stops at the first refusal, waits after a failure, and never saves an empty list."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from scrapers.uscm import download_uscm_mayors as uscm


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Run the download against made-up answers; returns (states asked, waits, file, how it stopped)."""

    def _run(answer, states):
        asked, waits = [], []

        def handler(request: httpx.Request) -> httpx.Response:
            asked.append(request.content.decode())
            return answer(len(asked))

        real = httpx.AsyncClient
        monkeypatch.setattr(uscm.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))

        async def wait(seconds):
            waits.append(seconds)

        monkeypatch.setattr(uscm.asyncio, "sleep", wait)
        monkeypatch.setattr(uscm, "CACHE_DIR", tmp_path)
        out, stopped = tmp_path / "list.json", None
        try:
            asyncio.run(uscm.main_async(states, 10.0, out))
        except SystemExit as exc:
            stopped = str(exc)
        return asked, waits, out, stopped

    return _run


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_the_run_and_saves_nothing(run, status):
    asked, _, out, stopped = run(lambda _n: httpx.Response(status), ["AL", "GA", "TX"])
    assert len(asked) == 1
    assert "refused" in stopped
    assert not out.exists()


def test_a_server_error_still_waits_before_the_next_state(run, monkeypatch):
    monkeypatch.setattr(uscm, "extract_mayors_from_results_html", lambda _html, _term: [{"mayor_name": "Ada Example"}])
    asked, waits, out, stopped = run(lambda n: httpx.Response(500 if n == 1 else 200, text="x"), ["AL", "GA"])
    assert len(asked) == 2 and waits == [10.0, 10.0] and stopped is None
    assert json.loads(out.read_text())["mayor_count"] == 1


def test_an_empty_list_is_never_saved(run):
    _, _, out, stopped = run(lambda _n: httpx.Response(200, text="<html></html>"), ["AL"])
    assert "nothing saved" in stopped
    assert not out.exists()
