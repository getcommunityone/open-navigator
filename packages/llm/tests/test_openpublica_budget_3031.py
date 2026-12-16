"""The spending budget in the Open Publica rewrite and Jev screen (#3031). No network, no database."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from functools import partial
from typing import Any

import pytest
from llm.openpublica import jev_screen as js
from llm.openpublica import rewrite as rw
from llm.typesafe.client import JevResponse
from llm.usage import budget

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
PRICES: dict = {
    "models": {
        "claude-haiku-5-5": {
            "source": "test",
            "read_date": "2026-12-01",
            "batch": {"input_usd_per_1m": 1.0, "output_usd_per_1m": 5.0},
        }
    },
    "gpus": {},
}


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    for name in list(os.environ):
        if name.startswith(("LLM_DAILY_BUDGET_USD", "LLM_BUDGET_USD_", "LLM_MONTHLY_BUDGET_USD")):
            monkeypatch.delenv(name, raising=False)


def _check(rows: list[dict[str, Any]] | None = None):
    """``check_budget`` over fixed usage rows, so no log file is read."""
    return partial(budget.check_budget, rows=list(rows or []), now=NOW, prices=PRICES)


def _chunk(n: int, chars: int = 4000) -> list[dict[str, Any]]:
    return [
        {
            "custom_id": f"m{i}",
            "params": {"system": "", "messages": [{"role": "user", "content": "x" * chars}]},
        }
        for i in range(n)
    ]


class FakeBatches:
    def __init__(self) -> None:
        self.created: list[int] = []

    def create(self, *, requests: list[dict[str, Any]]):
        self.created.append(len(requests))
        return argparse.Namespace(id=f"batch_{len(self.created)}", processing_status="in_progress")


class FakeAnthropic:
    def __init__(self) -> None:
        self.messages = argparse.Namespace(batches=FakeBatches())


# --- rewrite -----------------------------------------------------------------------------------------------------


def test_chunk_worst_case_prices_input_and_full_output() -> None:
    # 2 requests × 1,000 input tokens at $1/M + 2 × 1,024 output tokens at $5/M
    assert rw.chunk_worst_usd(_chunk(2), "claude-haiku-5-5", PRICES) == pytest.approx(
        (2000 * 1.0 + 2 * rw.MAX_TOKENS * 5.0) / 1_000_000
    )
    assert rw.chunk_worst_usd(_chunk(2), "unpriced-model", PRICES) == 0.0


def test_rewrite_at_default_budget_sends_nothing_and_makes_no_client() -> None:
    def no_client():
        raise AssertionError("no client at budget 0")

    recorded: list[str] = []
    out = rw.send_batches(
        [_chunk(2)],
        model="claude-haiku-5-5",
        record=lambda b, c: recorded.append(b.id),
        client_factory=no_client,
        check=_check(),
        prices=PRICES,
    )
    assert out["batch_ids"] == [] and recorded == []
    assert out["stopped"].startswith("skipped:") and "daily budget 0" in out["stopped"]


def test_rewrite_stops_cleanly_when_the_next_batch_would_pass_the_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    # Each chunk's worst case is about $0.0061; $0.01 fits the first but not the first plus the second.
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "0.01")
    fake = FakeAnthropic()
    recorded: list[str] = []
    out = rw.send_batches(
        [_chunk(1), _chunk(1), _chunk(1)],
        model="claude-haiku-5-5",
        record=lambda b, c: recorded.append(b.id),
        client_factory=lambda: fake,
        check=_check(),
        prices=PRICES,
    )
    assert out["batch_ids"] == ["batch_1"] == recorded
    assert fake.messages.batches.created == [1]
    assert "daily budget $0.01 reached" in out["stopped"]


def test_rewrite_sends_every_batch_within_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "5")
    fake = FakeAnthropic()
    out = rw.send_batches(
        [_chunk(2), _chunk(1)],
        model="claude-haiku-5-5",
        record=lambda b, c: None,
        client_factory=lambda: fake,
        check=_check(),
        prices=PRICES,
    )
    assert out == {"batch_ids": ["batch_1", "batch_2"]}


def test_rewrite_step_override_counts_its_own_stage(monkeypatch: pytest.MonkeyPatch) -> None:
    # The overall day is spent, but the rewrite has its own $1 and has spent nothing under its stage label.
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1")
    monkeypatch.setenv("LLM_BUDGET_USD_OPENPUBLICA_REWRITE", "1")
    spent = {
        "called_at": "2026-12-15T08:00:00+00:00",
        "model": "claude-haiku-5-5",
        "stage": "analyze-light",
        "is_ok": True,
        "billed_usd": 2.0,
    }
    assert rw.budget_stop("claude-haiku-5-5", 0.01, check=_check([spent])) is None
    spent["stage"] = rw.STAGE
    assert "openpublica_rewrite" in rw.budget_stop("claude-haiku-5-5", 0.01, check=_check([spent]))


# --- Jev screen --------------------------------------------------------------------------------------------------


class FakeJev:
    model = "jev-test"

    def __init__(self) -> None:
        self.calls = 0

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.calls += 1
        answers = {
            "meeting_kind": {"type": "choice", "probabilities": {"government_meeting": 0.9, "not_government": 0.1}},
            "has_decisions": {"type": "noul", "noul": 0.8},
            "right_meeting": {"type": "noul", "noul": 0.9},
        }
        return JevResponse.from_json({"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": 10}})


def _rows(n: int) -> list[dict[str, Any]]:
    return [
        {
            "meeting_id": f"m{i}",
            "video_id": None,
            "transcript_text": "The council met. The council voted on the budget.",
            "title": "City Council Meeting",
            "category_name": None,
            "city": "Mobile",
            "state": "AL",
            "government_name": None,
        }
        for i in range(n)
    ]


ARGS = argparse.Namespace(chunk_chars=js.DEFAULT_CHUNK_CHARS, max_chunks=js.DEFAULT_MAX_CHUNKS)


def _summary() -> dict[str, Any]:
    return {"selected": 0, "screened": 0, "empty": 0, "failed": 0, "input_tokens": 0}


def test_jev_at_default_budget_screens_nothing() -> None:
    client, written = FakeJev(), []
    summary = js.screen_rows(
        client, _rows(2), ARGS, write=written.append, summary=_summary(), model="jev-latest", rate=None, check=_check()
    )
    assert client.calls == 0 and written == []
    assert summary["screened"] == 0 and "daily budget 0" in summary["stopped"]


def test_jev_stops_when_the_monthly_jev_line_is_spent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "50")
    spent = {"called_at": "2026-12-02T08:00:00+00:00", "model": "jev-1.14.0", "is_ok": True, "billed_usd": 20.0}
    summary = js.screen_rows(
        FakeJev(), _rows(1), ARGS, write=lambda r: None, summary=_summary(), model="jev-latest", rate=None,
        check=_check([spent]),
    )  # fmt: skip
    assert "monthly jev- budget $20.00 reached" in summary["stopped"]


def test_jev_screens_every_meeting_within_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "5")
    client, written = FakeJev(), []
    summary = js.screen_rows(
        client, _rows(3), ARGS, write=written.append, summary=_summary(), model="jev-latest", rate=None, check=_check()
    )
    assert summary["screened"] == 3 and len(written) == 3 and "stopped" not in summary


def test_jev_meeting_estimate_uses_the_input_rate() -> None:
    text = "The council met. " * 100
    tokens = js.estimate_tokens(text, chunk_chars=js.DEFAULT_CHUNK_CHARS, max_chunks=js.DEFAULT_MAX_CHUNKS)
    rate = {"input_usd_per_1m": 2.0, "output_usd_per_1m": 0.0}
    assert js.meeting_worst_usd(
        text, chunk_chars=js.DEFAULT_CHUNK_CHARS, max_chunks=js.DEFAULT_MAX_CHUNKS, rate=rate
    ) == pytest.approx(tokens * 2.0 / 1_000_000)
    assert js.meeting_worst_usd(text, chunk_chars=1000, max_chunks=2, rate=None) == 0.0


def test_rewrite_counts_requests_in_uncollected_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    # One request's worst case is about $0.0061. With $0.01 a fresh run sends it; with one request still waiting in
    # an earlier, uncollected batch, the same run sends nothing.
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "0.01")
    kw: dict[str, Any] = {"model": "claude-haiku-5-5", "record": lambda b, c: None, "check": _check(), "prices": PRICES}
    assert rw.send_batches([_chunk(1)], client_factory=FakeAnthropic, **kw)["batch_ids"] == ["batch_1"]
    out = rw.send_batches([_chunk(1)], client_factory=FakeAnthropic, pending_requests=1, **kw)
    assert out["batch_ids"] == [] and "daily budget $0.01 reached" in out["stopped"]
