"""Reels 2-to-4-mention topic-minute Jev screen (llm.typesafe.screen_reel_minutes, #5743). No network, no DB."""

from __future__ import annotations

import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Self

import pytest
from llm.typesafe import screen_reel_minutes as srm
from llm.typesafe.client import JevAnswer, JevError, JevResponse

RATE = {"input_usd_per_1m": 1000.0, "output_usd_per_1m": 0.0}  # $0.001 per token: easy math


def _args(**kw: Any) -> argparse.Namespace:
    base = {
        "limit": 5000,
        "max_usd": 100.0,
        "dry_run": False,
        "since": "2025-01-01",
        "sample": None,
        "seed": 42,
        "workers": 1,
        "output_blind": "",
        "dsn": "",
        "model": "",
    }
    base.update(kw)
    return argparse.Namespace(**base)


def _row(
    video_id: str = "vid00000001",
    topic_id: int = 100001,
    start_seconds: Decimal = Decimal("100.000"),
    *,
    end_seconds: Decimal = Decimal("160.000"),
    n_mentions: int = 3,
    matched_phrases: list[str] | None = None,
    minute_text: str | None = "council discussed the proposed data center zoning variance",
    topic_name: str = "Data centers",
    segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "video_id": video_id,
        "topic_id": topic_id,
        "start_seconds": start_seconds,
        "end_seconds": end_seconds,
        "n_mentions": n_mentions,
        "matched_phrases": matched_phrases if matched_phrases is not None else ["data center"],
        "minute_text": minute_text,
        "topic_name": topic_name,
        "segments": segments,
    }


class FakeStore:
    def __init__(self, rows: list[dict[str, Any]], *, exists: bool = True) -> None:
        self.rows = list(rows)
        self.exists = exists
        self.saved: list[dict[str, Any]] = []
        self.ensured = False
        self.last_query: tuple[str, list[Any]] | None = None

    def table_exists(self) -> bool:
        return self.exists

    def ensure_table(self) -> None:
        self.ensured = True

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        self.last_query = (sql, list(params))
        return list(self.rows)

    def save(self, row: dict[str, Any]) -> None:
        self.saved.append(row)


class FakeClient:
    def __init__(
        self,
        p: float = 0.93,
        tokens: int | None = 10,
        model: str = "jev-1.14.0",
        fail_status: int | None = None,
    ) -> None:
        self.p, self.tokens, self.model, self.fail_status = p, tokens, model, fail_status
        self.seen: list[str] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.seen.append(state)
        if self.fail_status is not None:
            raise JevError("blocked", status_code=self.fail_status)
        return JevResponse(
            model=self.model,
            answers={srm.QUESTION_KEY: JevAnswer(type="noul", noul=self.p)},
            input_tokens=self.tokens,
            output_tokens=1,
            raw={},
        )


def test_question_version_is_stable_and_asks_nothing_about_public_speaking() -> None:
    expected = hashlib.sha256(json.dumps(srm.QUESTIONS, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    assert srm.QUESTION_VERSION == expected
    instructions = srm.QUESTIONS[srm.QUESTION_KEY]["instructions"].lower()
    # Respects jev-what-it-is-trusted-for.md (#3043): Jev is never asked who spoke or which side the public took.
    for forbidden in ("public_lean", "public_balance", "did the public", "which side", "who spoke"):
        assert forbidden not in instructions


def test_extract_minute_text_matches_busiest_minute_window() -> None:
    segs = [
        {"start": 90, "text": "too early"},
        {"start": 94, "text": "just in"},
        {"start": 120, "text": "data   center   hearing"},
        {"start": 160, "text": "at the end"},
        {"start": 161, "text": "too late"},
    ]
    assert srm.extract_minute_text(segs, Decimal(100), Decimal(160)) == "just in data center hearing at the end"
    assert srm.extract_minute_text(json.dumps(segs), 100, 160) == "just in data center hearing at the end"
    assert srm.extract_minute_text(None, 100, 160) == ""


def test_build_state_and_resolve_minute_text_fallback() -> None:
    state = srm.build_state("Data centers", ["data center", "server farm"], "  staff presented the data center plan ")
    assert "Topic: Data centers" in state
    assert "Matched phrases: data center, server farm" in state
    assert "staff presented the data center plan" in state
    assert srm.build_state("", ["data center"], "text") == ""
    assert srm.build_state("Data centers", ["data center"], "   ") == ""

    fallback_row = _row(
        minute_text=None,
        segments=[{"start": 100, "text": "reconstructed caption text"}],
    )
    assert srm.resolve_minute_text(fallback_row) == "reconstructed caption text"


def test_select_sql_best_first_and_never_reasks_same_minute_and_wording() -> None:
    sql, params = srm.select_sql(since="2025-01-01", limit=250, table_exists=True)
    assert "m.n_mentions >= 2" in sql
    assert "NOT (m.n_mentions >= 5 OR (m.n_mentions >= 4 AND coalesce(cardinality(m.matched_phrases), 0) >= 3))" in sql
    assert "NOT EXISTS (SELECT 1 FROM bronze.bronze_reel_minute_jev s" in sql
    assert "s.question_version = %s" in sql
    assert "ORDER BY m.n_mentions DESC, l.event_date DESC NULLS LAST, m.video_id, m.topic_id" in sql
    assert params == ["2025-01-01", srm.QUESTION_VERSION, 250]

    sample_sql, sample_params = srm.select_sql(since="2025-01-01", limit=5000, sample=200, seed=7, table_exists=False)
    assert "NOT EXISTS (SELECT 1 FROM bronze.bronze_reel_minute_jev" not in sample_sql
    assert "ORDER BY md5(m.video_id || '|' || m.topic_id::text || '|' || %s::text)" in sample_sql
    assert sample_params == ["2025-01-01", "7", 200]


def test_dry_run_sends_nothing_and_writes_no_bronze_rows(tmp_path: Path) -> None:
    store = FakeStore([_row()])
    made: list[FakeClient] = []
    blind = tmp_path / "blind.jsonl"

    out = srm.run_screen(
        _args(dry_run=True, output_blind=str(blind)),
        store=store,
        client_factory=lambda _m: made.append(FakeClient()) or made[-1],
        rate=RATE,
    )
    assert out["selected"] == 1 and out["screened"] == 0
    assert made == [] and store.saved == [] and not store.ensured
    # Blind output never contains Jev's probability.
    record = json.loads(blind.read_text(encoding="utf-8").strip())
    assert record["video_id"] == "vid00000001"
    assert "about_topic_p" not in record


def test_run_screen_saves_contract_columns_and_respects_budget_cap() -> None:
    rows = [_row("vid00000001"), _row("vid00000002"), _row("vid00000003")]
    store = FakeStore(rows)
    client = FakeClient(p=0.91, tokens=100)
    # Each row projects ~140 tokens (~$0.14 at RATE). Cap of $0.25 allows at most 1 call (spent $0.10 + projected $0.14 = $0.24 <= $0.25 -> 2 calls; let's use $0.20 so strictly 1 call).
    out = srm.run_screen(
        _args(max_usd=0.20),
        store=store,
        client_factory=lambda _m: client,
        rate=RATE,
    )
    assert out["screened"] == 1
    assert out["stopped_by_cap"] is True
    assert out["left"] == 2
    assert store.ensured is True
    saved = store.saved[0]
    assert set(saved.keys()) == {
        "video_id",
        "topic_id",
        "start_seconds",
        "question_version",
        "about_topic_p",
        "model",
        "screened_at",
    }
    assert saved["video_id"] == "vid00000001"
    assert saved["topic_id"] == 100001
    assert saved["about_topic_p"] == pytest.approx(0.91)
    assert saved["question_version"] == srm.QUESTION_VERSION


def test_run_screen_stops_cleanly_on_402_and_supports_concurrent_workers() -> None:
    store = FakeStore([_row("vid00000001"), _row("vid00000002")])
    out = srm.run_screen(
        _args(max_usd=10.0),
        store=store,
        client_factory=lambda _m: FakeClient(fail_status=402),
        rate=RATE,
    )
    assert out["screened"] == 0 and out["failed"] == 1 and out["left"] == 1

    store2 = FakeStore([_row("vid00000001"), _row("vid00000002"), _row("vid00000003")])
    out2 = srm.run_screen(
        _args(max_usd=10.0, workers=3),
        store=store2,
        client_factory=lambda _m: FakeClient(p=0.88, tokens=50),
        rate=RATE,
    )
    assert out2["screened"] == 3 and len(store2.saved) == 3


def test_evaluate_cutoff_requires_both_blind_judges_at_90_percent() -> None:
    # 12 items: k0..k8 (true, 0.90), k9 (false, 0.85), k10..k11 (false, 0.84).
    # At 0.84 -> 9/12 = 75% (fail); at 0.85 -> 9/10 = 90% (pass).
    scores = {f"k{i}": (0.90 if i < 9 else 0.85 if i == 9 else 0.84) for i in range(12)}
    judge_a = {f"k{i}": (i < 9) for i in range(12)}
    judge_b = {f"k{i}": (i < 9) for i in range(12)}
    res = srm.evaluate_cutoff(judge_a, judge_b, scores, min_precision=0.90)
    assert res is not None
    assert res["cutoff"] == pytest.approx(0.85)
    assert res["precision_a"] >= 0.90 and res["precision_b"] >= 0.90

    # When Judge B only reaches 80% even at the top cutoff, returns None (nothing added).
    weak_b = {f"k{i}": (i < 7) for i in range(12)}
    assert srm.evaluate_cutoff(judge_a, weak_b, scores, min_precision=0.90) is None
