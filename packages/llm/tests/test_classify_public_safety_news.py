"""Tests for llm.typesafe.classify_public_safety_news (#5009). No network calls or database needed."""

from __future__ import annotations

import argparse
import json
from typing import Any

from llm.typesafe import classify_public_safety_news as mod
from llm.typesafe.client import JevAnswer, JevResponse


class _FakeStore:
    def __init__(self, rows: list[dict[str, Any]], exists: bool = True) -> None:
        self.rows = rows
        self.exists = exists
        self.saved: list[dict[str, Any]] = []
        self.ensured = False

    def table_exists(self) -> bool:
        return self.exists

    def ensure_table(self) -> None:
        self.ensured = True

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        return list(self.rows)

    def save(self, row: dict[str, Any]) -> None:
        self.saved.append(row)


class _FakeClient:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or "jev-test-1"
        self.calls: list[str] = []

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.calls.append(state)
        return JevResponse(
            model=self.model,
            answers={
                "public_safety_topic": JevAnswer(
                    type="choice",
                    choice="fire-and-ems",
                    confidence=0.92,
                    probabilities={"fire-and-ems": 0.92, "police-staffing": 0.05, "other": 0.03},
                ),
                "is_serious_public_safety": JevAnswer(type="noul", noul=0.84),
                "is_policy_or_budget": JevAnswer(type="noul", noul=0.15),
                "severity_score": JevAnswer(type="score", score=2.7),
            },
            input_tokens=700,
            output_tokens=20,
            raw={},
        )


def test_build_state_includes_deduped_archive_tags() -> None:
    state = mod.build_state(
        "Three-alarm warehouse fire downtown",
        "Local News",
        ["Government Access TV", "fire", "  Fire  ", ""],
    )
    assert state == "Three-alarm warehouse fire downtown\nLocal News\nTags: Government Access TV, fire"
    assert mod.build_state("  ", "Local News", ["fire"]) == ""


def test_select_sql_skips_already_classified_items() -> None:
    sql, params = mod.select_sql(limit=50, table_exists=True)
    assert f"NOT EXISTS (SELECT 1 FROM {mod.TABLE}" in sql
    assert params == [50]

    sql_first, _ = mod.select_sql(limit=25, table_exists=False)
    assert "NOT EXISTS" not in sql_first


def test_dry_run_makes_no_calls_and_saves_nothing() -> None:
    store = _FakeStore([{"news_item_id": "n1", "title": "Fire response review", "publisher": "Daily"}])
    created: list[_FakeClient] = []

    def factory(model: str | None) -> _FakeClient:
        c = _FakeClient(model)
        created.append(c)
        return c

    args = argparse.Namespace(limit=10, apply=False, max_usd=None, model=None)
    summary = mod.run_classify(args, store=store, client_factory=factory, rate={"input_usd_per_1m": 1.0})
    assert summary["selected"] == 1
    assert summary["classified"] == 0
    assert summary["estimated_cost_usd"] is not None
    assert created == []
    assert store.saved == []
    assert not store.ensured


def test_apply_stores_topic_and_structured_rationale() -> None:
    store = _FakeStore([
        {
            "news_item_id": "n1",
            "title": "Three-alarm warehouse fire",
            "publisher": "Daily",
            "tags": ["Public Access TV", "Fire"],
        }
    ])
    args = argparse.Namespace(limit=10, apply=True, max_usd=1.0, model=None)
    summary = mod.run_classify(args, store=store, client_factory=_FakeClient, rate={"input_usd_per_1m": 1.0})
    assert summary["classified"] == 1
    assert store.ensured
    assert len(store.saved) == 1
    saved = store.saved[0]
    assert saved["public_safety_topic"] == "fire-and-ems"
    assert saved["topic_confidence"] == 0.92
    assert json.loads(saved["topic_probabilities"])["fire-and-ems"] == 0.92
    assert saved["is_serious_public_safety_p"] == 0.84
    assert saved["is_policy_or_budget_p"] == 0.15
    assert saved["severity_score"] == 2.7
    assert saved["source_tags"] == ["Public Access TV", "Fire"]
