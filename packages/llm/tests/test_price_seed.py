"""The dbt price seeds match prices.yaml, and the seed-based pricing the llm_call_cost mart uses
agrees with llm.usage.prices.call_cost_usd (#2072)."""

from __future__ import annotations

import csv
import re
from datetime import UTC, date, datetime, time
from typing import Any

import pytest
from llm.usage.price_seed import (
    MODEL_PRICE_CSV,
    PEAK_WINDOW_CSV,
    SEEDS_DIR,
    render_seeds,
)
from llm.usage.prices import AUDIO_STAGES, call_cost_usd, load_prices


def test_committed_seeds_match_prices_yaml() -> None:
    for name, text in render_seeds(load_prices()).items():
        assert (SEEDS_DIR / name).read_text(encoding="utf-8") == text, (
            f"{name} is stale: run python -m llm.usage.price_seed --write"
        )


def _read(name: str) -> list[dict[str, str]]:
    with (SEEDS_DIR / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def seed_cost(
    row: dict[str, Any], prices: list[dict[str, str]], windows: list[dict[str, str]]
) -> float | None:
    """Python twin of models/marts/llm_call_cost.sql, reading only the seed CSVs."""
    model = row.get("model") or ""
    mode = row.get("api_mode") or "interactive"
    moment = datetime.fromisoformat(row["called_at"]).astimezone(UTC)
    keys = [k for k in {p["model_key"] for p in prices} if model.startswith(k)]
    key = max(keys, key=len, default=None)
    rows = [p for p in prices if p["model_key"] == key and p["api_mode"] == mode]
    timed = any(p["rate_window"] != "all" for p in rows)
    in_peak = any(
        w["model_key"] == key
        and int(w["weekday"]) == moment.isoweekday()
        and time.fromisoformat(w["start_utc"])
        <= moment.time()
        < time.fromisoformat(w["end_utc"])
        for w in windows
    )
    window = "all" if not timed else "peak" if in_peak else "off_peak"
    hit = [
        p for p in rows
        if p["rate_window"] == window
        and (not p["valid_until"] or moment.date() <= date.fromisoformat(p["valid_until"]))
    ]  # fmt: skip
    if not hit:
        return None
    p = hit[0]
    inp, out = row.get("input_token_count"), row.get("output_token_count")
    if inp is None or out is None:
        return None
    audio = row.get("stage") in AUDIO_STAGES and p["audio_input_usd_per_1m"] != ""
    input_rate = float(p["audio_input_usd_per_1m" if audio else "input_usd_per_1m"])
    cached = row.get("cached_input_token_count") or 0
    thinking = row.get("thinking_token_count") or 0
    if cached and p["cached_input_usd_per_1m"] == "":
        return None
    return round(
        (
            max(inp - cached, 0) * input_rate
            + cached * float(p["cached_input_usd_per_1m"] or 0)
            + (out + thinking) * float(p["output_usd_per_1m"])
        )
        / 1_000_000,
        6,
    )


def _call(model: str, at: str, **kw: Any) -> dict[str, Any]:
    base = {"model": model, "api_mode": "interactive", "called_at": at,
            "input_token_count": 10_000, "output_token_count": 500}  # fmt: skip
    return {**base, **kw}


# 2026-12-07 is a Monday; 02:00Z is inside a DeepSeek peak window, 05:00Z and a Sunday are not.
FIXTURES = {
    "interactive": _call("gemini-2.5-flash-lite", "2026-12-05T12:00:00Z"),
    "batch": _call("gemini-2.5-flash", "2026-12-05T12:00:00Z", api_mode="batch"),
    "cached": _call(
        "gemini-2.5-flash-lite", "2026-12-05T12:00:00Z", cached_input_token_count=4_000
    ),
    "dated_variant": _call(
        "gemini-2.5-flash-lite-preview-09-2026", "2026-12-05T12:00:00Z"
    ),
    "thinking": _call(
        "gemini-2.5-flash", "2026-12-05T12:00:00Z", thinking_token_count=900
    ),
    "deepseek_peak": _call("deepseek-v4-flash", "2026-12-07T02:00:00Z"),
    "deepseek_peak_end_excluded": _call("deepseek-v4-flash", "2026-12-07T04:00:00Z"),
    "deepseek_off_peak": _call("deepseek-v4-flash", "2026-12-07T05:00:00Z"),
    "deepseek_weekend": _call("deepseek-v4-pro", "2026-12-06T02:00:00Z"),
    "deepseek_cached": _call(
        "deepseek-v4-pro", "2026-12-07T07:00:00Z", cached_input_token_count=2_000
    ),
    "valid_until_passed": _call("gemini-3.6-flash", "2027-01-02T12:00:00Z"),
    "valid_until_last_day": _call("gemini-3.6-flash", "2026-12-31T23:59:00Z"),
    "audio": _call(
        "gemini-3.1-flash-lite", "2026-12-12T12:00:00Z", stage="audio_transcribe"
    ),
    "audio_model_text_stage": _call(
        "gemini-3.1-flash-lite", "2026-12-12T12:00:00Z", stage="part1"
    ),
    "audio_stage_no_audio_rate": _call(
        "gemini-2.5-flash-lite", "2026-12-12T12:00:00Z", stage="audio_transcribe"
    ),
    "unknown_model": _call("mystery-model-1", "2026-12-05T12:00:00Z"),
    "no_rate_for_mode": _call(
        "deepseek-v4-flash", "2026-12-07T02:00:00Z", api_mode="batch"
    ),
    "local_model": _call("gemma-4-31b", "2026-12-05T12:00:00Z", api_mode="local"),
    "jev": _call("jev-1.14.0", "2026-12-05T12:00:00Z"),
    "jev_cached_no_rate": _call(
        "jev-1.14.0", "2026-12-05T12:00:00Z", cached_input_token_count=100
    ),
    "null_input": _call(
        "gemini-2.5-flash-lite", "2026-12-05T12:00:00Z", input_token_count=None
    ),
    "null_output": _call(
        "gemini-2.5-flash-lite", "2026-12-05T12:00:00Z", output_token_count=None
    ),
    "null_mode": _call("gemini-2.5-flash-lite", "2026-12-05T12:00:00Z", api_mode=None),
    "tz_offset_peak": _call(
        "deepseek-v4-flash", "2026-12-06T20:00:00-06:00"
    ),  # Mon 02:00Z
}


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_seed_pricing_matches_call_cost_usd(name: str) -> None:
    row = FIXTURES[name]
    expected = call_cost_usd(row, load_prices())
    assert seed_cost(row, _read(MODEL_PRICE_CSV), _read(PEAK_WINDOW_CSV)) == expected


def test_audio_stages_in_the_mart_match_prices_py() -> None:
    sql = (SEEDS_DIR.parent / "models" / "marts" / "llm_call_cost.sql").read_text(encoding="utf-8")
    listed = re.search(r"w\.stage in \(([^)]*)\)", sql)
    assert listed and tuple(re.findall(r"'([^']+)'", listed[1])) == AUDIO_STAGES


def test_audio_call_costs_the_audio_rate() -> None:
    prices = load_prices()
    audio, text = (call_cost_usd(FIXTURES[n], prices) for n in ("audio", "audio_model_text_stage"))
    # 10,000 input and 500 output tokens: 0.50 vs 0.25 per 1M in, 1.50 out.
    assert (audio, text) == (0.00575, 0.00325)


def test_fixtures_cover_priced_and_unpriced_outcomes() -> None:
    prices = load_prices()
    costs = {n: call_cost_usd(r, prices) for n, r in FIXTURES.items()}
    assert (
        costs["deepseek_peak"] == 2 * costs["deepseek_off_peak"]
    )  # off-peak is half of peak
    assert costs["deepseek_peak_end_excluded"] == costs["deepseek_off_peak"]
    assert costs["jev"] is not None  # output is free, input still costs
    assert (
        costs["valid_until_passed"] is None
        and costs["valid_until_last_day"] is not None
    )
    assert costs["unknown_model"] is None and costs["local_model"] is None
    assert costs["jev_cached_no_rate"] is None and costs["null_input"] is None
