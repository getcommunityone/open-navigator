"""Unit tests for Jev meeting body classification (no network, no database)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from llm.typesafe import classify_meeting_body as mod
from llm.typesafe.client import JevError

SEED_CSV = (
    Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "meeting_body_type_label.csv"
)


class FakeStore:
    def __init__(self, rows: list[dict[str, Any]], *, exists: bool = True) -> None:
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


class FakeClient:
    def __init__(self, body_type: str = "council", confidence: float = 0.91, tokens: int = 120) -> None:
        self.body_type = body_type
        self.confidence = confidence
        self.tokens = tokens
        self.calls: list[dict[str, Any]] = []
        self.model = "jev-test"

    def __enter__(self) -> FakeClient:
        return self

    def __exit__(self, *_: Any) -> None:
        return None

    def system_one(self, *, state: str, questions: dict[str, Any]) -> Any:
        self.calls.append({"state": state, "questions": questions})
        ans = SimpleNamespace(
            choice=self.body_type,
            confidence=self.confidence,
            probabilities={self.body_type: self.confidence, "unknown": round(1 - self.confidence, 4)},
        )
        return SimpleNamespace(answers={"body_type": ans}, model=self.model, input_tokens=self.tokens)


def test_body_type_criteria_matches_seed_plus_unknown() -> None:
    with SEED_CSV.open(newline="") as fh:
        seed_types = {row["body_type"] for row in csv.DictReader(fh)}
    assert set(mod.BODY_TYPE_CRITERIA.keys()) == seed_types | {"unknown"}


def test_build_state_includes_metadata_and_truncates_excerpt() -> None:
    long_text = "x" * (mod.MAX_EXCERPT_CHARS + 500)
    state = mod.build_state(
        title="Regular Meeting",
        jurisdiction_name="Williston",
        state_code="VT",
        jurisdiction_type="town",
        transcript_excerpt=long_text,
    )
    assert "Title: Regular Meeting" in state
    assert "Place: Williston, VT" in state
    assert "Government type: town" in state
    assert "Opening transcript excerpt:" in state
    excerpt_part = state.split("Opening transcript excerpt:\n", 1)[1]
    assert len(excerpt_part) == mod.MAX_EXCERPT_CHARS


def test_select_sql_filters_missing_and_state() -> None:
    sql, params = mod.select_sql(limit=25, state="vt", only_missing=True, table_exists=True)
    assert "mbt.body_type IS NULL" in sql
    assert "mbt.state_code = %s" in sql
    assert "NOT EXISTS" in sql
    assert params == ["VT", mod.QUESTION_VERSION, 25]


def test_select_sql_reads_raw_text_column() -> None:
    sql, _ = mod.select_sql(limit=5)
    assert "left(t.raw_text," in sql
    assert "bronze.bronze_event_youtube_transcript" in sql
    assert ".transcript," not in sql
    assert "tr.transcript)" not in sql


def test_excerpt_has_no_inline_caption_stamps() -> None:
    raw = "[0:00:01] call to order of the\n[0:00:04] planning commission"
    store = FakeStore([{"video_id": "v1", "title": "Meeting", "transcript_excerpt": raw}])
    client = FakeClient()
    args = mod._parse_args(["--limit", "5", "--apply", "--max-usd", "1.0"])
    mod.run_classify(args, store=store, client_factory=lambda _m: client, rate=None)
    state = client.calls[0]["state"]
    assert "[0:00" not in state
    assert "call to order of the planning commission" in state


def test_select_sql_calibration_mode() -> None:
    sql, params = mod.select_sql(limit=10, only_missing=False, rescreen=True, table_exists=True)
    assert "mbt.body_type IS NOT NULL" in sql
    assert "coalesce(mbt.body_source, '') <> 'jev'" in sql
    assert "NOT EXISTS" not in sql
    assert params == [10]


def test_dry_run_does_not_call_jev() -> None:
    store = FakeStore([{"video_id": "v1", "title": "Regular Meeting", "state_code": "VT"}])
    client = FakeClient()
    args = mod._parse_args(["--limit", "5"])
    summary = mod.run_classify(
        args,
        store=store,
        client_factory=lambda _m: client,
        rate={"input_usd_per_1m": 1.0},
    )
    assert summary["selected"] == 1
    assert summary["classified"] == 0
    assert client.calls == []
    assert store.saved == []
    assert not store.ensured


def test_apply_saves_row_and_respects_max_usd() -> None:
    rows = [
        {"video_id": "v1", "title": "Meeting 1", "transcript_excerpt": "Call to order"},
        {"video_id": "v2", "title": "Meeting 2", "transcript_excerpt": "Call to order"},
    ]
    store = FakeStore(rows)
    client = FakeClient(body_type="planning_zoning", confidence=0.84, tokens=1_000_000)
    args = mod._parse_args(["--limit", "10", "--apply", "--max-usd", "0.5"])
    summary = mod.run_classify(
        args,
        store=store,
        client_factory=lambda _m: client,
        rate={"input_usd_per_1m": 1.0},
    )
    assert summary["classified"] == 1
    assert summary["stopped_by_cap"] is True
    assert store.ensured is True
    assert len(store.saved) == 1
    saved = store.saved[0]
    assert saved["video_id"] == "v1"
    assert saved["body_type"] == "planning_zoning"
    assert saved["body_type_confidence"] == 0.84
    assert saved["has_transcript"] is True
    assert json.loads(saved["body_type_probabilities"])["planning_zoning"] == 0.84


def test_apply_continues_on_transient_jev_error() -> None:
    class FlakyClient(FakeClient):
        def system_one(self, *, state: str, questions: dict[str, Any]) -> Any:
            if not self.calls:
                self.calls.append({"state": state})
                raise JevError("timeout", status_code=503)
            return super().system_one(state=state, questions=questions)

    store = FakeStore([{"video_id": "v1", "title": "A"}, {"video_id": "v2", "title": "B"}])
    args = mod._parse_args(["--limit", "5", "--apply", "--max-usd", "1.0"])
    summary = mod.run_classify(args, store=store, client_factory=lambda _m: FlakyClient(), rate=None)
    assert summary["failed"] == 1
    assert summary["classified"] == 1


def test_apply_raises_on_auth_jev_error() -> None:
    class AuthFailClient(FakeClient):
        def system_one(self, *, state: str, questions: dict[str, Any]) -> Any:
            raise JevError("unauthorized", status_code=401)

    store = FakeStore([{"video_id": "v1", "title": "A"}])
    args = mod._parse_args(["--limit", "5", "--apply", "--max-usd", "1.0"])
    with pytest.raises(JevError):
        mod.run_classify(args, store=store, client_factory=lambda _m: AuthFailClient(), rate=None)


def test_summarize_calibration() -> None:
    rows = [
        {"predicted_body_type": "council", "confidence": 0.92, "actual_body_type": "council"},
        {"predicted_body_type": "council", "confidence": 0.72, "actual_body_type": "committee"},
        {"predicted_body_type": "unknown", "confidence": 0.95, "actual_body_type": "council"},
        {"predicted_body_type": "school_board", "confidence": 0.55, "actual_body_type": "school_board"},
    ]
    cal = mod.summarize_calibration(rows, thresholds=(0.5, 0.7, 0.9))
    assert cal["total_joined"] == 4
    assert cal["thresholds"]["0.5"] == {"kept": 3, "skipped": 1, "correct": 2, "accuracy": 0.6667}
    assert cal["thresholds"]["0.7"] == {"kept": 2, "skipped": 2, "correct": 1, "accuracy": 0.5}
    assert cal["thresholds"]["0.9"] == {"kept": 1, "skipped": 3, "correct": 1, "accuracy": 1.0}


@pytest.mark.parametrize(
    "argv",
    [
        ["--apply"],
        ["--apply", "--max-usd", "0"],
        ["--apply", "--max-usd", "-1"],
        ["--apply", "--max-usd", "nan"],
        ["--apply", "--max-usd", "inf"],
    ],
)
def test_apply_cli_requires_positive_max_usd(argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        mod._parse_args(argv)


@pytest.mark.parametrize("max_usd", [None, 0.0, -0.5, float("nan"), float("inf")])
def test_run_classify_requires_positive_max_usd_on_apply(max_usd: float | None) -> None:
    store = FakeStore([{"video_id": "v1", "title": "Regular Meeting"}])
    client = FakeClient()
    args = SimpleNamespace(
        limit=5,
        state=None,
        apply=True,
        rescreen=False,
        for_calibration=False,
        max_usd=max_usd,
        model=None,
    )
    with pytest.raises(ValueError, match="max-usd"):
        mod.run_classify(args, store=store, client_factory=lambda _m: client, rate={"input_usd_per_1m": 1.0})
    assert client.calls == []
    assert store.saved == []


def test_dry_run_and_calibrate_allow_missing_max_usd() -> None:
    dry = mod._parse_args(["--limit", "5"])
    assert dry.apply is False
    assert dry.max_usd is None
    cal = mod._parse_args(["--calibrate"])
    assert cal.calibrate is True
    assert cal.max_usd is None


def test_dbt_meeting_body_type_filters_jev_question_version() -> None:
    sql_path = Path(__file__).resolve().parents[3] / "dbt_project" / "models" / "marts" / "meeting_body_type.sql"
    sql = sql_path.read_text()
    assert "question_version" in sql
    assert "jev_body_type_question_version" in sql
    assert mod.QUESTION_VERSION in sql
