"""#3479: privacy redaction runs off the asyncio event loop and stays snapshot-safe."""

from __future__ import annotations

import asyncio
import threading
import time

from pydantic import BaseModel

from api import privacy_redaction as pr


class _QuoteItem(BaseModel):
    state_code: str = "AL"
    jurisdiction_name: str = "Tuscaloosa"
    excerpt: str


class _QuoteList(BaseModel):
    items: list[_QuoteItem]


def _load_takes(monkeypatch, seconds: float, cache: dict) -> None:
    async def load(timeout: float | None = None) -> None:
        await asyncio.sleep(seconds)
        now = time.monotonic()
        pr._cache.update(at=now, ok=True, by_place={"AL|exampleton": frozenset({"new name"})}, by_state={}, loaded_at=now)

    monkeypatch.setattr(pr, "_cache", cache)
    monkeypatch.setattr(pr, "_load", load)
    monkeypatch.setattr(pr, "_lock", asyncio.Lock())
    monkeypatch.setattr(pr, "_refreshing", None)


def test_an_hourly_refresh_keeps_nobody_waiting(monkeypatch) -> None:
    """An answer uses the officials we hold while the new list loads (#5547)."""
    held = {"AL|exampleton": frozenset({"old name"})}
    then = time.monotonic() - pr._TTL_S - 1
    _load_takes(monkeypatch, 0.2, {"at": then, "ok": True, "by_place": held, "by_state": {}, "loaded_at": then})

    async def run():
        t0 = time.monotonic()
        await asyncio.gather(*(pr.ensure_officials() for _ in range(5)))
        waited, meanwhile = time.monotonic() - t0, pr.officials_for("AL", "Exampleton")
        await pr._refreshing
        return waited, meanwhile, pr.officials_for("AL", "Exampleton")

    waited, meanwhile, after = asyncio.run(run())
    assert waited < 0.1 and meanwhile == {"old name"} and after == {"new name"}


def test_the_first_load_is_waited_for(monkeypatch) -> None:
    _load_takes(monkeypatch, 0.05, {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}, "loaded_at": 0.0})

    async def run():
        await pr.ensure_officials()
        return pr.officials_for("AL", "Exampleton")

    assert asyncio.run(run()) == {"new name"}


def _held(age: float, **over) -> dict:
    then = time.monotonic() - age
    return {"at": then, "ok": True, "by_place": {"AL|exampleton": frozenset({"old name"})}, "by_state": {}, "loaded_at": then, **over}


def _fails(monkeypatch) -> None:
    async def load(timeout: float | None = None) -> None:
        raise TypeError("a real error in the load")

    monkeypatch.setattr(pr, "_load", load)


def test_a_list_whose_refresh_keeps_failing_is_dropped_after_a_while_5947(monkeypatch) -> None:
    async def ask():
        await pr.ensure_officials()
        if pr._refreshing is not None:
            await pr._refreshing
        return pr.officials_for("AL", "Exampleton")

    _load_takes(monkeypatch, 0, _held(pr._MAX_AGE_S - 60))
    _fails(monkeypatch)
    assert asyncio.run(ask()) == {"old name"}  # a missed hour or two keeps the list
    # A failed try a minute ago would hold off the next one, but never past the limit.
    _load_takes(monkeypatch, 0, _held(pr._MAX_AGE_S + 60, at=time.monotonic() - 60, ok=False))
    _fails(monkeypatch)
    assert asyncio.run(ask()) == frozenset() and not pr.officials_loaded()  # every name is shortened
    _load_takes(monkeypatch, 0, _held(pr._MAX_AGE_S + 60))
    assert asyncio.run(ask()) == {"new name"}  # the answer waited for the new list


def test_a_list_read_before_the_data_changed_is_not_kept_5947(monkeypatch) -> None:
    """An hourly refresh can be reading the old list when a publish drops it. What it read is thrown away."""
    reads: list[str] = []

    async def read():
        name = "Pat Example" if not reads else "Sam Sample"
        reads.append(name)
        if len(reads) == 1:
            pr.clear_officials()
        return [{"state_code": "AL", "jurisdiction": "Exampleton", "full_name": name, "office": "government"}], []

    monkeypatch.setattr(pr, "_cache", _held(pr._TTL_S + 1))
    monkeypatch.setattr(pr, "_lock", asyncio.Lock())
    monkeypatch.setattr(pr, "_read_officials", read)
    asyncio.run(pr._refresh(background=True))
    assert reads == ["Pat Example", "Sam Sample"]
    assert pr.officials_for("AL", "Exampleton") == {"sam sample"}


def test_the_time_limit_is_for_the_database_not_for_building_the_list(monkeypatch) -> None:
    """On a busy machine the build outlasted the limit, and every official's name was shortened for five minutes (#5547)."""

    async def read():
        return [{"state_code": "AL", "jurisdiction": "Exampleton", "full_name": "Alex Thistlewood", "office": "government"}], []

    def slow_build(officials, members):
        time.sleep(0.15)
        return build(officials, members)

    build = pr.build_official_index
    monkeypatch.setattr(pr, "_cache", {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}, "loaded_at": 0.0})
    monkeypatch.setattr(pr, "_lock", asyncio.Lock())
    monkeypatch.setattr(pr, "_read_officials", read)
    monkeypatch.setattr(pr, "build_official_index", slow_build)
    monkeypatch.setattr(pr, "_LOAD_TIMEOUT_S", 0.05)
    asyncio.run(pr.ensure_officials())
    assert pr.officials_loaded() and pr.officials_for("AL", "Exampleton")


def test_a_database_that_never_answers_is_given_up_on(monkeypatch) -> None:
    monkeypatch.setattr(pr, "_cache", {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}, "loaded_at": 0.0})
    monkeypatch.setattr(pr, "_lock", asyncio.Lock())
    monkeypatch.setattr(pr, "_read_officials", lambda: asyncio.sleep(5))
    monkeypatch.setattr(pr, "_LOAD_TIMEOUT_S", 0.05)
    asyncio.run(pr.ensure_officials())
    assert not pr.officials_loaded() and pr._fresh()


def test_redact_response_runs_off_event_loop(monkeypatch) -> None:
    """redact_response must execute redact_payload in a worker thread, not on the event loop thread."""
    monkeypatch.setattr(
        pr,
        "_cache",
        {
            "at": time.monotonic(),
            "loaded_at": time.monotonic(),
            "ok": True,
            "by_place": {"AL|tuscaloosa": frozenset({"kip tyner"})},
            "by_state": {},
        },
    )
    seen: dict[str, int] = {}
    orig = pr.redact_payload

    def spy(*args, **kwargs):
        seen["worker_thread"] = threading.get_ident()
        return orig(*args, **kwargs)

    monkeypatch.setattr(pr, "redact_payload", spy)

    async def run():
        seen["loop_thread"] = threading.get_ident()
        payload = _QuoteList(
            items=[
                _QuoteItem(
                    excerpt="Next speaker is Johnathan Pemberton of 412 Elm Street; Councilman Kip Tyner replied."
                )
            ]
        )
        return await pr.redact_response(payload)

    result = asyncio.run(run())
    assert seen["worker_thread"] != seen["loop_thread"]
    out = result.items[0].excerpt
    assert "Pemberton" not in out
    assert "412 Elm" not in out
    assert "Kip Tyner" in out


def test_officials_for_respects_snapshot(monkeypatch) -> None:
    """A worker thread using a snapshot sees the snapshot even after _cache is cleared."""
    monkeypatch.setattr(
        pr,
        "_cache",
        {
            "at": time.monotonic(),
            "loaded_at": time.monotonic(),
            "ok": True,
            "by_place": {"AL|tuscaloosa": frozenset({"kip tyner"})},
            "by_state": {"TX": frozenset({"jane roe"})},
        },
    )
    snap = (pr._cache["by_place"], pr._cache["by_state"])
    monkeypatch.setitem(pr._cache, "by_place", {})
    monkeypatch.setitem(pr._cache, "by_state", {})

    assert pr.officials_for("AL", "Tuscaloosa", _officials=snap) == frozenset({"kip tyner"})
    assert pr.officials_for("TX", None, _officials=snap) == frozenset({"jane roe"})
    assert pr.officials_for("AL", "Tuscaloosa") == frozenset()


def test_topic_outcomes_copies_cached_model_before_redacting() -> None:
    """topic_outcomes deep-copies the cached model so concurrent threaded redactions cannot race."""
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "api" / "routes" / "topic_outcomes.py").read_text()
    assert "model_copy(deep=True)" in src
