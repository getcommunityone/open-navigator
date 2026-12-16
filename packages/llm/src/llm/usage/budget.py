"""Spending budget for paid model calls (#3031).

A paid call goes out only if it fits every limit that applies:

* **Daily**, ``LLM_DAILY_BUDGET_USD`` (default **0**: no paid model is called). A step can have its own daily
  limit, ``LLM_BUDGET_USD_<STEP>`` (for example ``LLM_BUDGET_USD_ANALYZE_LIGHT``); when set it replaces the
  daily limit for that step and is compared with that step's spend today. The step is the launcher's
  (``step``, from the usage rows' ``step`` label, which ``LLM_USAGE_STEP`` sets; #3031) or, without one, the
  prompt ``stage``. A step's limit is looked up first, then the stage's.
* **Monthly in total**, ``LLM_MONTHLY_BUDGET_USD`` (default 200).
* **Monthly per model**, ``LLM_MONTHLY_BUDGET_USD_<MODEL>`` (for example ``LLM_MONTHLY_BUDGET_USD_CLAUDE_HAIKU_5_5``).
  The defaults are the owner's split of the $200 month (2026-12-10, D9 and D10 on #3031). A model with no
  default and no env limit is held only by the daily and monthly totals.

Spend is read from the usage logs (``llm_calls_YYYYMMDD.jsonl``, see ``llm.usage.calls``), in UTC days and
months, at what each call was billed. A successful call with no sourced price adds nothing it can't prove; it
is counted in ``unpriced_calls`` so the gap is visible.

    from llm.usage.budget import require_budget, BudgetExceeded

    try:
        require_budget(model="claude-haiku-5-5", stage="analyze-light")
    except BudgetExceeded as exc:
        logger.warning("skipped: {}", exc)

Check from the command line: ``python -m llm.usage.budget --model claude-haiku-5-5 --stage analyze-light``
(exits 0 when the call fits, 3 when it doesn't).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.usage.calls import current_step, usage_log_dir
from llm.usage.prices import call_cost_usd, load_prices

DAILY_ENV = "LLM_DAILY_BUDGET_USD"
STEP_ENV_PREFIX = "LLM_BUDGET_USD_"
MONTHLY_ENV = "LLM_MONTHLY_BUDGET_USD"
MONTHLY_MODEL_ENV_PREFIX = "LLM_MONTHLY_BUDGET_USD_"

DEFAULT_DAILY_USD = 0.0
DEFAULT_MONTHLY_USD = 200.0
# The owner's monthly split by model (#3031, 2026-12-10). A key ending in "-" matches every model that starts
# with it ("jev-" covers jev-1.13.0 and jev-1.14.0). "web_search" is Claude's web search tool, logged as its own
# model name.
DEFAULT_MONTHLY_BY_MODEL: dict[str, float] = {
    "gemini-3.1-flash-lite": 100.0,
    "claude-haiku-5-5": 45.0,
    "claude-sonnet-5-5": 25.0,
    "jev-": 20.0,
    "web_search": 10.0,
}

EXIT_OVER_BUDGET = 3


class BudgetExceeded(RuntimeError):
    """Raised by ``require_budget`` when a paid call doesn't fit the budget."""

    def __init__(self, decision: BudgetDecision) -> None:
        super().__init__(decision.reason)
        self.decision = decision


@dataclass
class BudgetDecision:
    allowed: bool
    reason: str
    model: str
    model_key: str
    stage: str | None
    daily_limit_usd: float
    daily_spent_usd: float
    daily_scope: str  # "all steps" or the step whose own limit applies
    monthly_limit_usd: float
    monthly_spent_usd: float
    model_monthly_limit_usd: float | None
    model_monthly_spent_usd: float
    unpriced_calls: int
    blocked_by: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def env_suffix(name: str) -> str:
    """``claude-haiku-5-5`` → ``CLAUDE_HAIKU_5_5``; ``jev-`` → ``JEV``; ``analyze-light`` → ``ANALYZE_LIGHT``."""
    return re.sub(r"[^A-Z0-9]+", "_", str(name or "").upper()).strip("_")


def _env_usd(name: str, default: float | None) -> float | None:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        # A typo must not lift the limit: fall back to the default (0 for the daily budget).
        return default
    if not math.isfinite(value):
        # "inf" or "nan" would lift or confuse the limit: treat it as a typo.
        return default
    return max(0.0, value)


def _utc_stamp(called_at: Any) -> str:
    """A row's ``called_at`` as a UTC ``YYYY-MM-DDTHH:MM:SS`` string ("" when it doesn't parse).

    Rows from ``record_llm_call`` are already UTC; a caller-supplied time with another offset is converted
    so it lands on the right UTC day and month."""
    text = str(called_at or "").strip()
    if not text:
        return ""
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text[:10] if len(text) >= 10 else ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")


def model_key(model: str) -> str:
    """The budget line a model is counted on: its ``DEFAULT_MONTHLY_BY_MODEL`` key, else the model itself."""
    name = str(model or "")
    for key in DEFAULT_MONTHLY_BY_MODEL:
        # "jev-" covers every Jev version; "claude-haiku-5-5" also covers a dated
        # or suffixed name such as "claude-haiku-5-5-20261201".
        prefix = key if key.endswith("-") else key + "-"
        if name == key or name.startswith(prefix):
            return key
    return name


def model_monthly_limit(model: str) -> float | None:
    key = model_key(model)
    return _env_usd(
        MONTHLY_MODEL_ENV_PREFIX + env_suffix(key), DEFAULT_MONTHLY_BY_MODEL.get(key)
    )


def daily_limit(stage: str | None, step: str | None = None) -> tuple[float, str]:
    """``(limit, scope)``: the launcher step's own daily limit when set, else the stage's, else the overall one."""
    for name in (step, stage):
        if name:
            own = _env_usd(STEP_ENV_PREFIX + env_suffix(name), None)
            if own is not None:
                return own, str(name)
    return float(_env_usd(DAILY_ENV, DEFAULT_DAILY_USD) or 0.0), "all steps"


def monthly_limit() -> float:
    return float(_env_usd(MONTHLY_ENV, DEFAULT_MONTHLY_USD) or 0.0)


def _billed_usd(row: dict[str, Any], prices: dict[str, Any]) -> float | None:
    """What one successful call was billed (same rule as the report), or ``None`` when unpriced."""
    if not row.get("is_ok"):
        return 0.0  # failed calls report no tokens and are not billed
    if row.get("billed_usd") is not None:
        try:
            return float(row["billed_usd"])
        except (TypeError, ValueError):
            return None
    if row.get("api_key_tier") == "free" and row.get("provider", "gemini") == "gemini":
        return 0.0
    if row.get("list_usd") is not None:
        try:
            return float(row["list_usd"])
        except (TypeError, ValueError):
            return None
    return call_cost_usd(row, prices)


def month_rows(log_dir: Path, now: datetime) -> Iterable[dict[str, Any]]:
    """Usage rows from this UTC month's log files only, so a check stays cheap."""
    month = now.astimezone(UTC).strftime("%Y-%m")
    stamp = month.replace("-", "")
    for path in sorted(Path(log_dir).glob(f"llm_calls_{stamp}*.jsonl")):
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue  # the report warns about these; the guard just skips them
                if (
                    isinstance(row, dict)
                    and _utc_stamp(row.get("called_at"))[:7] == month
                ):
                    yield row


@dataclass
class _Spend:
    today_total: float = 0.0
    today_by_stage: dict[str, float] = field(default_factory=dict)
    today_by_step: dict[str, float] = field(default_factory=dict)
    month_total: float = 0.0
    month_by_key: dict[str, float] = field(default_factory=dict)
    calls_by_key: dict[str, int] = field(default_factory=dict)
    unpriced_by_key: dict[str, int] = field(default_factory=dict)


def _tally(
    rows: Iterable[dict[str, Any]], prices: dict[str, Any], now: datetime
) -> _Spend:
    now = now.astimezone(UTC)
    today, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
    spend = _Spend()
    for row in rows:
        called = _utc_stamp(row.get("called_at"))
        if called[:7] != month:
            continue
        key = model_key(str(row.get("model") or ""))
        spend.calls_by_key[key] = spend.calls_by_key.get(key, 0) + 1
        cost = _billed_usd(row, prices)
        if cost is None:
            spend.unpriced_by_key[key] = spend.unpriced_by_key.get(key, 0) + 1
            continue
        spend.month_total += cost
        spend.month_by_key[key] = spend.month_by_key.get(key, 0.0) + cost
        if called[:10] == today:
            spend.today_total += cost
            stage = str(row.get("stage") or "")
            spend.today_by_stage[stage] = spend.today_by_stage.get(stage, 0.0) + cost
            step = str(row.get("step") or "")
            if step:
                spend.today_by_step[step] = spend.today_by_step.get(step, 0.0) + cost
    return spend


def check_budget(
    *,
    model: str,
    stage: str | None = None,
    step: str | None = None,
    estimate_usd: float = 0.0,
    now: datetime | None = None,
    rows: Iterable[dict[str, Any]] | None = None,
    log_dir: Path | None = None,
    prices: dict[str, Any] | None = None,
) -> BudgetDecision:
    """Whether a paid call to ``model`` (for ``stage`` in launcher ``step``, costing about ``estimate_usd``) fits every
    limit. ``step`` defaults to ``LLM_USAGE_STEP``, so a check inside a launched worker sees its step's limit."""
    now = now or datetime.now(UTC)
    prices = prices if prices is not None else load_prices()
    if rows is None:
        rows = month_rows(log_dir or usage_log_dir(), now)
    spend = _tally(rows, prices, now)
    key = model_key(model)
    est = max(0.0, float(estimate_usd or 0.0))

    step = step or current_step()
    d_limit, d_scope = daily_limit(stage, step)
    if d_scope == "all steps":
        d_spent = spend.today_total
    elif step and d_scope == str(step):
        d_spent = spend.today_by_step.get(str(step), 0.0)
    else:
        d_spent = spend.today_by_stage.get(str(stage), 0.0)
    m_limit = monthly_limit()
    mm_limit = model_monthly_limit(model)
    mm_spent = spend.month_by_key.get(key, 0.0)

    blocked: list[str] = []
    reasons: list[str] = []

    def _over(label: str, limit: float, spent: float) -> None:
        if limit <= 0:
            blocked.append(label)
            reasons.append(f"{label} budget 0")
        elif spent >= limit or spent + est > limit:
            blocked.append(label)
            reasons.append(f"{label} budget ${limit:.2f} reached (spent ${spent:.2f})")

    _over("daily" if d_scope == "all steps" else f"daily {d_scope}", d_limit, d_spent)
    _over("monthly", m_limit, spend.month_total)
    if mm_limit is not None:
        _over(f"monthly {key}", mm_limit, mm_spent)

    allowed = not blocked
    unpriced = spend.unpriced_by_key.get(key, 0)
    if unpriced:
        # Unpriced calls add nothing we can prove, so the guard can't hold them: say so every time.
        logger.warning(
            "{} call(s) to {} this month have no sourced price in prices.yaml; "
            "the budget can't count them",
            unpriced,
            key,
        )
    reason = "within budget" if allowed else "skipped: " + "; ".join(reasons)
    return BudgetDecision(
        allowed=allowed,
        reason=reason,
        model=str(model),
        model_key=key,
        stage=stage,
        daily_limit_usd=d_limit,
        daily_spent_usd=round(d_spent, 4),
        daily_scope=d_scope,
        monthly_limit_usd=m_limit,
        monthly_spent_usd=round(spend.month_total, 4),
        model_monthly_limit_usd=mm_limit,
        model_monthly_spent_usd=round(mm_spent, 4),
        unpriced_calls=spend.unpriced_by_key.get(key, 0),
        blocked_by=blocked,
    )


def require_budget(**kwargs: Any) -> BudgetDecision:
    """``check_budget``, raising ``BudgetExceeded`` when the call doesn't fit."""
    decision = check_budget(**kwargs)
    if not decision.allowed:
        raise BudgetExceeded(decision)
    return decision


def month_to_date(
    rows: Iterable[dict[str, Any]],
    prices: dict[str, Any],
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """One row per budget line this UTC month: spend against its limit (``None`` when it has none)."""
    now = now or datetime.now(UTC)
    spend = _tally(rows, prices, now)
    keys = sorted(set(DEFAULT_MONTHLY_BY_MODEL) | set(spend.calls_by_key))
    out: list[dict[str, Any]] = []
    for key in keys:
        out.append(
            {
                "month": now.astimezone(UTC).strftime("%Y-%m"),
                "model": key,
                "call_count": spend.calls_by_key.get(key, 0),
                "unpriced_call_count": spend.unpriced_by_key.get(key, 0),
                "spent_usd": round(spend.month_by_key.get(key, 0.0), 4),
                "limit_usd": model_monthly_limit(key),
            }
        )
    out.append(
        {
            "month": now.astimezone(UTC).strftime("%Y-%m"),
            "model": "total",
            "call_count": sum(spend.calls_by_key.values()),
            "unpriced_call_count": sum(spend.unpriced_by_key.values()),
            "spent_usd": round(spend.month_total, 4),
            "limit_usd": monthly_limit(),
        }
    )
    return out


def budget_summary(
    rows: Iterable[dict[str, Any]] | None = None,
    prices: dict[str, Any] | None = None,
    *,
    now: datetime | None = None,
    log_dir: Path | None = None,
) -> dict[str, Any]:
    """Today's spend against the daily budget and this month's per model, for the batch-jobs page (#3031).

    ``daily_limit_usd`` is the overall daily budget (0 means paid jobs refuse to start). ``lines`` are the
    ``month_to_date`` rows without the total, which comes back as ``total``."""
    now = now or datetime.now(UTC)
    prices = prices if prices is not None else load_prices()
    if rows is None:
        rows = month_rows(log_dir or usage_log_dir(), now)
    rows = list(rows)
    spend = _tally(rows, prices, now)
    d_limit, _scope = daily_limit(None)
    lines = month_to_date(rows, prices, now=now)
    total = next(r for r in lines if r["model"] == "total")
    blocked_by: list[str] = []
    if d_limit <= 0 or spend.today_total >= d_limit:
        blocked_by.append("daily")
    if total["limit_usd"] is not None and (total["limit_usd"] <= 0 or total["spent_usd"] >= total["limit_usd"]):
        blocked_by.append("monthly")
    # A model over its own monthly limit blocks only that model's jobs; it is named so the page can say which.
    over_models = [
        r["model"]
        for r in lines
        if r["model"] != "total" and r["limit_usd"] is not None and r["call_count"] > 0
        and r["spent_usd"] >= r["limit_usd"]
    ]
    blocked_by += [f"monthly {m}" for m in over_models]
    return {
        "month": now.astimezone(UTC).strftime("%Y-%m"),
        "day": now.astimezone(UTC).strftime("%Y-%m-%d"),
        "daily_limit_usd": d_limit,
        "daily_spent_usd": round(spend.today_total, 4),
        # Every paid job is refused when the daily or monthly total is reached (a model's own limit stops only it).
        "paid_jobs_blocked": "daily" in blocked_by or "monthly" in blocked_by,
        "blocked_by": blocked_by,
        "lines": [r for r in lines if r["model"] != "total"],
        "total": total,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Would a paid model call fit the spending budget? (#3031)"
    )
    parser.add_argument("--model", required=True)
    parser.add_argument("--stage", default=None)
    parser.add_argument(
        "--step", default=None, help="The launcher step (default LLM_USAGE_STEP), for LLM_BUDGET_USD_<STEP>."
    )
    parser.add_argument("--estimate-usd", type=float, default=0.0)
    parser.add_argument("--log-dir", default=None)
    parser.add_argument(
        "--soft",
        action="store_true",
        help="Exit 0 even when the call doesn't fit (print 'skipped: …'), for launchers that run with set -e",
    )
    args = parser.parse_args(argv)
    decision = check_budget(
        model=args.model,
        stage=args.stage,
        step=args.step,
        estimate_usd=args.estimate_usd,
        log_dir=Path(args.log_dir).expanduser() if args.log_dir else None,
    )
    print(decision.reason)
    print(
        f"daily ({decision.daily_scope}): ${decision.daily_spent_usd:.2f} of ${decision.daily_limit_usd:.2f}; "
        f"month: ${decision.monthly_spent_usd:.2f} of ${decision.monthly_limit_usd:.2f}; "
        f"{decision.model_key}: ${decision.model_monthly_spent_usd:.2f} of "
        + (
            f"${decision.model_monthly_limit_usd:.2f}"
            if decision.model_monthly_limit_usd is not None
            else "no limit"
        )
    )
    if decision.unpriced_calls:
        print(
            f"{decision.unpriced_calls} call(s) this month have no sourced price and are not counted."
        )
    return 0 if decision.allowed or args.soft else EXIT_OVER_BUDGET


if __name__ == "__main__":
    sys.exit(main())
