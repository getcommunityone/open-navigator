"""#3031: usage rows carry the launcher step, and LLM_BUDGET_USD_<STEP> compares that step's own spend.

No network, no database, no model.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime

import pytest
from llm.usage import budget, calls, load_bronze

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
NO_PRICES: dict = {"models": {}, "gpus": {}}


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith(("LLM_DAILY_BUDGET_USD", "LLM_BUDGET_USD_", "LLM_MONTHLY_BUDGET_USD", "LLM_USAGE_STEP")):
            monkeypatch.delenv(name, raising=False)


def _row(usd: float, *, stage: str, step: str | None) -> dict:
    return {
        "called_at": "2026-12-15T08:00:00+00:00",
        "provider": "anthropic",
        "model": "claude-haiku-5-5",
        "stage": stage,
        "step": step,
        "is_ok": True,
        "billed_usd": usd,
    }


def _check(rows, **kw):
    return budget.check_budget(rows=rows, now=NOW, prices=NO_PRICES, model="claude-haiku-5-5", **kw)


ROWS = [
    _row(3.0, stage="part1", step="analyze-light"),
    _row(1.0, stage="part2", step="reports-light"),
    _row(0.5, stage="openpublica-rewrite", step=None),
]


def test_current_step_comes_from_the_context_then_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    assert calls.current_step({}) is None
    monkeypatch.setenv("LLM_USAGE_STEP", "analyze-light")
    assert calls.current_step({}) == "analyze-light"
    assert calls.current_step({"step": "reports-full"}) == "reports-full"


def test_recorded_row_carries_the_step(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path))
    monkeypatch.setattr(calls, "usage_log_dir", lambda: tmp_path)
    monkeypatch.setenv("LLM_USAGE_STEP", "analyze-light")
    with calls.llm_call_context(stage="part1"):
        row = calls.record_llm_call(provider="anthropic", model="claude-haiku-5-5", usage=None, is_ok=True)
    assert row["stage"] == "part1" and row["step"] == "analyze-light"
    monkeypatch.delenv("LLM_USAGE_STEP")
    assert calls.record_llm_call(provider="anthropic", model="m", usage=None, is_ok=True)["step"] is None


def test_bronze_load_has_the_step_column() -> None:
    assert "step" in load_bronze.LLM_CALL_COLUMNS and "step" in load_bronze.LLM_CALL_ADDED_COLUMNS
    row = {"llm_call_id": "x", "step": "analyze-light"}
    (values,) = load_bronze.to_tuples([row], load_bronze.LLM_CALL_COLUMNS)
    assert values[load_bronze.LLM_CALL_COLUMNS.index("step")] == "analyze-light"


def test_step_limit_compares_only_that_steps_spend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_ANALYZE_LIGHT", "3")
    monkeypatch.setenv("LLM_BUDGET_USD_REPORTS_LIGHT", "3")
    over = _check(ROWS, step="analyze-light")
    assert over.allowed is False and over.daily_scope == "analyze-light" and over.daily_spent_usd == 3.0
    ok = _check(ROWS, step="reports-light")
    assert ok.allowed is True and ok.daily_spent_usd == 1.0


def test_step_defaults_to_the_launchers_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_REPORTS_LIGHT", "2")
    monkeypatch.setenv("LLM_USAGE_STEP", "reports-light")
    d = _check(ROWS, stage="part2")
    assert d.daily_scope == "reports-light" and d.daily_spent_usd == 1.0 and d.allowed is True


def test_step_limit_wins_over_a_stage_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_ANALYZE_LIGHT", "10")
    monkeypatch.setenv("LLM_BUDGET_USD_PART1", "1")
    d = _check(ROWS, stage="part1", step="analyze-light")
    assert d.daily_scope == "analyze-light" and d.allowed is True


def test_without_a_step_limit_the_stage_limit_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_OPENPUBLICA_REWRITE", "1")
    d = _check(ROWS, stage="openpublica-rewrite", step="analyze-light")
    assert d.daily_scope == "openpublica-rewrite" and d.daily_spent_usd == 0.5 and d.allowed is True


def test_without_any_own_limit_the_daily_total_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "4")
    d = _check(ROWS, step="analyze-light")
    assert d.daily_scope == "all steps" and d.daily_spent_usd == 4.5 and d.allowed is False


def test_cli_takes_a_step(tmp_path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    now = datetime.now(UTC)
    rows = [{**r, "called_at": now.isoformat()} for r in ROWS]
    (tmp_path / f"llm_calls_{now:%Y%m%d}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    monkeypatch.setenv("LLM_BUDGET_USD_REPORTS_LIGHT", "2")
    monkeypatch.setattr(budget, "load_prices", lambda: NO_PRICES)
    code = budget.main(["--model", "claude-haiku-5-5", "--step", "reports-light", "--log-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "daily (reports-light): $1.00 of $2.00" in out


def test_an_env_step_without_its_own_limit_leaves_a_stage_limit_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """A job that passes only ``stage`` (the Open Publica question-side job) keeps its stage limit even when it runs
    under a launcher step, unless that step has a limit of its own."""
    monkeypatch.setenv("LLM_USAGE_STEP", "analyze-light")
    monkeypatch.setenv("LLM_BUDGET_USD_OPENPUBLICA_REWRITE", "1")
    d = _check(ROWS, stage="openpublica-rewrite")
    assert d.daily_scope == "openpublica-rewrite" and d.daily_spent_usd == 0.5


def test_rows_from_before_the_step_label_count_only_toward_the_totals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_ANALYZE_LIGHT", "10")
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "10")
    old = [_row(4.0, stage="part1", step=None)]
    assert _check(old, step="analyze-light").daily_spent_usd == 0.0
    assert _check(old).daily_spent_usd == 4.0


def test_added_columns_go_through_the_lock_safe_helper_2345() -> None:
    # one source of truth for the names; the helper adds only the missing ones
    assert tuple(load_bronze.LLM_CALL_NEW_COLUMNS) == load_bronze.LLM_CALL_ADDED_COLUMNS
    import inspect

    assert "ADD COLUMN" not in inspect.getsource(load_bronze.load)
