"""#3031: the nightly per-step cost summary from the usage logs.

No network, no database, no model.
"""

from __future__ import annotations

import json
import sys

import pytest
from llm.usage import report

NO_PRICES: dict = {"models": {}, "gpus": {}}


def _row(day: str, *, step: str | None, stage: str = "part1", video: str | None = "v1", ok: bool = True,
         billed: float | None = None) -> dict:  # fmt: skip
    return {
        "called_at": f"{day}T03:00:00+00:00",
        "provider": "anthropic",
        "model": "claude-haiku-5-5",
        "stage": stage,
        "step": step,
        "video_id": video,
        "is_ok": ok,
        "billed_usd": billed,
    }


ROWS = [
    _row("2026-12-16", step="analyze-light", video="v1", billed=0.25),
    _row("2026-12-16", step="analyze-light", video="v1", billed=0.25),
    _row("2026-12-16", step="analyze-light", video="v2", ok=False),
    _row("2026-12-16", step="reports-light", stage="part2", video="v3", billed=0.5),
    _row("2026-12-16", step=None, stage="openpublica-rewrite", video=None, billed=None),
    _row("2026-12-15", step="analyze-light", video="v9", billed=9.0),
]


def _by_step(rows: list[dict]) -> dict[str, dict]:
    return {r["step"]: r for r in rows}


def test_one_row_per_step_with_meetings_failures_and_cost() -> None:
    out = _by_step(report.summarize_steps(ROWS, NO_PRICES, since="2026-12-16"))
    light = out["analyze-light"]
    assert light["call_count"] == 3
    assert light["ok_call_count"] == 2
    assert light["failed_call_count"] == 1
    assert light["meeting_count"] == 2  # v1 twice, v2 failed but tried
    assert light["billed_usd"] == 0.5
    assert out["reports-light"]["billed_usd"] == 0.5


def test_a_row_with_no_step_is_reported_under_its_stage_and_an_unpriced_call_adds_nothing() -> None:
    out = _by_step(report.summarize_steps(ROWS, NO_PRICES, since="2026-12-16"))
    rewrite = out["openpublica-rewrite"]
    assert rewrite["unpriced_call_count"] == 1
    assert rewrite["billed_usd"] == 0
    assert rewrite["meeting_count"] == 0


def test_total_row_comes_last_and_sums_the_steps() -> None:
    rows = report.summarize_steps(ROWS, NO_PRICES, since="2026-12-16")
    total = rows[-1]
    assert total["step"] == report.TOTAL_STEP
    assert total["call_count"] == 5
    assert total["ok_call_count"] == 4
    assert total["meeting_count"] == 3
    assert total["unpriced_call_count"] == 1
    assert total["billed_usd"] == 1.0


def test_since_and_until_bound_the_days() -> None:
    only_15 = report.summarize_steps(ROWS, NO_PRICES, since="2026-12-15", until="2026-12-15")
    assert [r["step"] for r in only_15] == ["analyze-light", report.TOTAL_STEP]
    assert only_15[-1]["billed_usd"] == 9.0


def test_no_rows_gives_no_total() -> None:
    assert report.summarize_steps([], NO_PRICES) == []


def test_cli_steps_json(tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "llm_calls_2026-12-16.jsonl").write_text("\n".join(json.dumps(r) for r in ROWS), encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv",
        ["report", "--log-dir", str(tmp_path), "--steps", "--since", "2026-12-16", "--json"],
    )  # fmt: skip
    report.main()
    steps = json.loads(capsys.readouterr().out)["steps"]
    assert steps[-1] == {
        "step": "TOTAL", "call_count": 5, "ok_call_count": 4, "failed_call_count": 1, "meeting_count": 3,
        "unpriced_call_count": 1, "billed_usd": 1.0,
    }  # fmt: skip


def test_cli_steps_table(tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "llm_calls_2026-12-16.jsonl").write_text("\n".join(json.dumps(r) for r in ROWS), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["report", "--log-dir", str(tmp_path), "--steps", "--since", "2026-12-16"])
    report.main()
    out = capsys.readouterr().out
    assert "analyze-light" in out and "TOTAL" in out
    assert "no sourced price" in out
