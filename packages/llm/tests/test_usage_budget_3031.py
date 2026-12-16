"""Spending budget for paid model calls (#3031). No network, no database."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from llm.usage import budget

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
NO_PRICES: dict = {"models": {}, "gpus": {}}


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    for name in list(os.environ):
        if name.startswith(
            ("LLM_DAILY_BUDGET_USD", "LLM_BUDGET_USD_", "LLM_MONTHLY_BUDGET_USD")
        ):
            monkeypatch.delenv(name, raising=False)


def _row(
    model: str,
    usd: float | None,
    *,
    day: str = "2026-12-15",
    stage: str = "analyze-light",
    ok: bool = True,
):
    return {
        "called_at": f"{day}T08:00:00+00:00",
        "provider": "anthropic",
        "model": model,
        "stage": stage,
        "is_ok": ok,
        "billed_usd": usd,
    }


def _check(rows, **kw):
    return budget.check_budget(rows=rows, now=NOW, prices=NO_PRICES, **kw)


def test_default_daily_budget_is_zero_and_blocks_every_paid_call() -> None:
    d = _check([], model="claude-haiku-5-5", stage="analyze-light")
    assert d.allowed is False
    assert d.daily_limit_usd == 0
    assert "budget 0" in d.reason and d.reason.startswith("skipped:")


def test_within_daily_budget_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "5")
    d = _check([_row("claude-haiku-5-5", 1.25)], model="claude-haiku-5-5")
    assert d.allowed is True
    assert d.daily_spent_usd == 1.25


def test_run_stops_when_daily_spend_reaches_the_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "2")
    rows = [_row("claude-haiku-5-5", 1.0), _row("claude-haiku-5-5", 1.0)]
    d = _check(rows, model="claude-haiku-5-5")
    assert d.allowed is False
    assert d.blocked_by == ["daily"]
    with pytest.raises(budget.BudgetExceeded):
        budget.require_budget(
            rows=rows, now=NOW, prices=NO_PRICES, model="claude-haiku-5-5"
        )


def test_estimate_that_would_pass_the_budget_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "2")
    d = _check(
        [_row("claude-haiku-5-5", 1.5)], model="claude-haiku-5-5", estimate_usd=0.75
    )
    assert d.allowed is False


def test_yesterday_does_not_count_against_today(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "2")
    d = _check(
        [_row("claude-haiku-5-5", 5.0, day="2026-12-14")], model="claude-haiku-5-5"
    )
    assert d.allowed is True
    assert d.daily_spent_usd == 0
    assert d.monthly_spent_usd == 5.0


def test_step_override_replaces_the_daily_budget_for_that_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_BUDGET_USD_ANALYZE_LIGHT", "3")
    rows = [
        _row("claude-haiku-5-5", 2.0, stage="analyze-light"),
        _row("claude-haiku-5-5", 9.0, stage="other"),
    ]
    d = _check(rows, model="claude-haiku-5-5", stage="analyze-light")
    assert d.allowed is True
    assert d.daily_scope == "analyze-light" and d.daily_spent_usd == 2.0
    # Another step still has the overall daily budget of 0.
    assert (
        _check(rows, model="claude-haiku-5-5", stage="reports-light").allowed is False
    )


def test_model_monthly_limit_defaults_to_the_owner_split(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1000")
    rows = [_row("claude-haiku-5-5", 45.0, day="2026-12-02")]
    d = _check(rows, model="claude-haiku-5-5")
    assert d.model_monthly_limit_usd == 45.0
    assert d.allowed is False and d.blocked_by == ["monthly claude-haiku-5-5"]
    # Other models have their own line.
    assert _check(rows, model="claude-sonnet-5-5").allowed is True


def test_model_monthly_limit_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1000")
    monkeypatch.setenv("LLM_MONTHLY_BUDGET_USD_CLAUDE_HAIKU_5_5", "60")
    d = _check(
        [_row("claude-haiku-5-5", 45.0, day="2026-12-02")], model="claude-haiku-5-5"
    )
    assert d.allowed is True and d.model_monthly_limit_usd == 60.0


def test_monthly_total_holds_every_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1000")
    monkeypatch.setenv("LLM_MONTHLY_BUDGET_USD", "50")
    rows = [
        _row("gemini-3.1-flash-lite", 30.0, day="2026-12-01"),
        _row("claude-sonnet-5-5", 20.0, day="2026-12-03"),
    ]
    d = _check(rows, model="claude-haiku-5-5")
    assert d.allowed is False and d.blocked_by == ["monthly"]


def test_jev_versions_share_one_line_and_last_month_is_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1000")
    rows = [
        _row("jev-1.13.0", 12.0, day="2026-12-01"),
        _row("jev-1.14.0", 8.0, day="2026-12-05"),
        _row("jev-1.14.0", 99.0, day="2026-11-30"),
    ]
    d = _check(rows, model="jev-1.14.0")
    assert d.model_key == "jev-"
    assert d.model_monthly_spent_usd == 20.0
    assert d.allowed is False


def test_failed_calls_cost_nothing_and_unpriced_calls_are_counted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1")
    rows = [_row("claude-haiku-5-5", None, ok=False), _row("claude-haiku-5-5", None)]
    d = _check(rows, model="claude-haiku-5-5")
    assert d.daily_spent_usd == 0
    assert d.unpriced_calls == 1
    assert d.allowed is True


def test_bad_env_value_keeps_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "lots")
    assert _check([], model="claude-haiku-5-5").allowed is False


def test_month_to_date_lists_every_line_and_the_total() -> None:
    rows = [
        _row("claude-haiku-5-5", 4.0, day="2026-12-02"),
        _row("jev-1.14.0", 1.5, day="2026-12-03"),
    ]
    out = {r["model"]: r for r in budget.month_to_date(rows, NO_PRICES, now=NOW)}
    assert (
        out["claude-haiku-5-5"]["spent_usd"] == 4.0
        and out["claude-haiku-5-5"]["limit_usd"] == 45.0
    )
    assert out["jev-"]["spent_usd"] == 1.5
    assert out["web_search"]["spent_usd"] == 0
    assert out["total"]["spent_usd"] == 5.5 and out["total"]["limit_usd"] == 200.0


def _write_log(log_dir: Path, rows: list[dict]) -> None:
    by_file: dict[str, list[dict]] = {}
    for r in rows:
        by_file.setdefault(r["called_at"][:10].replace("-", ""), []).append(r)
    for stamp, items in by_file.items():
        (log_dir / f"llm_calls_{stamp}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in items) + "\nnot json\n", encoding="utf-8"
        )


def test_reads_only_this_months_log_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "10")
    _write_log(
        tmp_path,
        [
            _row("claude-haiku-5-5", 3.0),
            _row("claude-haiku-5-5", 50.0, day="2026-11-30"),
        ],
    )
    d = budget.check_budget(
        model="claude-haiku-5-5", now=NOW, log_dir=tmp_path, prices=NO_PRICES
    )
    assert d.allowed is True and d.monthly_spent_usd == 3.0


def test_cli_exit_codes(tmp_path: Path) -> None:
    env = {"PATH": "/usr/bin:/bin", "LLM_USAGE_LOG_DIR": str(tmp_path)}
    import os

    env.update(
        {
            k: v
            for k, v in os.environ.items()
            if k in ("PYTHONPATH", "VIRTUAL_ENV", "HOME")
        }
    )
    cmd = [
        sys.executable,
        "-m",
        "llm.usage.budget",
        "--model",
        "claude-haiku-5-5",
        "--log-dir",
        str(tmp_path),
    ]
    blocked = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
    assert blocked.returncode == budget.EXIT_OVER_BUDGET, blocked.stderr
    assert "budget 0" in blocked.stdout
    allowed = subprocess.run(
        cmd,
        env={**env, "LLM_DAILY_BUDGET_USD": "5"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert allowed.returncode == 0, allowed.stderr


def test_report_month_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    from llm.usage import report

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    _write_log(tmp_path, [_row("claude-haiku-5-5", 2.5, day=today)])
    monkeypatch.setattr(
        sys, "argv", ["report", "--log-dir", str(tmp_path), "--month", "--json"]
    )
    report.main()
    out = json.loads(capsys.readouterr().out)["month_to_date"]
    haiku = next(r for r in out if r["model"] == "claude-haiku-5-5")
    assert haiku["spent_usd"] == 2.5 and haiku["limit_usd"] == 45.0


def test_suffixed_model_names_count_on_their_line() -> None:
    assert budget.model_key("claude-haiku-5-5-20261201") == "claude-haiku-5-5"
    assert budget.model_key("gemini-3.1-flash-lite-preview") == "gemini-3.1-flash-lite"
    assert budget.model_key("claude-haiku-5-50") == "claude-haiku-5-50"
    assert budget.model_monthly_limit("claude-haiku-5-5-20261201") == 45.0


@pytest.mark.parametrize("raw", ["inf", "Infinity", "1e999", "nan"])
def test_non_finite_env_values_keep_the_default(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", raw)
    assert _check([], model="claude-haiku-5-5").allowed is False


def test_called_at_with_an_offset_lands_on_its_utc_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "2")
    # 2026-12-14 20:00 in Chicago is 2026-12-15 02:00 UTC: today.
    row = {**_row("claude-haiku-5-5", 2.0), "called_at": "2026-12-14T20:00:00-06:00"}
    d = _check([row], model="claude-haiku-5-5")
    assert d.daily_spent_usd == 2.0 and d.allowed is False


def test_cli_soft_exits_zero_when_over_budget(tmp_path: Path) -> None:
    rc = budget.main(
        ["--model", "claude-haiku-5-5", "--log-dir", str(tmp_path), "--soft"]
    )
    assert rc == 0


# --- budget_summary: the batch-jobs page's budget panel (#3031, part 2) ---


def test_budget_summary_defaults_block_paid_jobs() -> None:
    s = budget.budget_summary([], NO_PRICES, now=NOW)
    assert s["month"] == "2026-12" and s["day"] == "2026-12-15"
    assert s["daily_limit_usd"] == 0
    assert s["daily_spent_usd"] == 0
    assert s["paid_jobs_blocked"] is True
    assert s["total"]["model"] == "total" and s["total"]["limit_usd"] == 200
    assert {line["model"] for line in s["lines"]} >= {"claude-haiku-5-5", "jev-"}
    assert all(line["model"] != "total" for line in s["lines"])


def test_budget_summary_counts_today_and_month(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "5")
    rows = [
        _row("claude-haiku-5-5", 1.5),
        _row("claude-haiku-5-5", 2.0, day="2026-12-01"),
        _row("jev-1.14.0", None),
        _row("claude-haiku-5-5", 9.0, day="2026-11-30"),  # last month: not counted
    ]
    s = budget.budget_summary(rows, NO_PRICES, now=NOW)
    assert s["daily_spent_usd"] == 1.5
    assert s["paid_jobs_blocked"] is False
    haiku = next(line for line in s["lines"] if line["model"] == "claude-haiku-5-5")
    assert haiku["spent_usd"] == 3.5 and haiku["limit_usd"] == 45 and haiku["call_count"] == 2
    jev = next(line for line in s["lines"] if line["model"] == "jev-")
    assert jev["unpriced_call_count"] == 1
    assert s["total"]["spent_usd"] == 3.5


def test_budget_summary_blocks_when_today_reaches_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "1")
    s = budget.budget_summary([_row("claude-haiku-5-5", 1.0)], NO_PRICES, now=NOW)
    assert s["paid_jobs_blocked"] is True


def test_budget_summary_blocks_when_the_month_is_spent(monkeypatch: pytest.MonkeyPatch) -> None:
    # Review of #3849: a spent month must show as blocked even with daily room left.
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "10")
    s = budget.budget_summary([_row("claude-haiku-5-5", 210.0, day="2026-12-02")], NO_PRICES, now=NOW)
    assert s["daily_spent_usd"] == 0
    assert s["paid_jobs_blocked"] is True
    assert "monthly" in s["blocked_by"] and "monthly claude-haiku-5-5" in s["blocked_by"]


def test_budget_summary_one_model_over_its_limit_names_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "10")
    s = budget.budget_summary([_row("claude-sonnet-5-5", 25.0, day="2026-12-02")], NO_PRICES, now=NOW)
    assert s["paid_jobs_blocked"] is False
    assert s["blocked_by"] == ["monthly claude-sonnet-5-5"]
