"""#1553: the failure breakdown reads every stage's own error column; report stages are one non-retryable group.

#1574: analysis stages are grouped by reason, with an accurate retryable flag and how to retry."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Self

import pytest

_PATH = Path(__file__).resolve().parents[1] / "api" / "batch_jobs" / "failure_reasons.py"
_spec = importlib.util.spec_from_file_location("failure_reasons_1553_under_test", _PATH)
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)


class _Cur:
    def __init__(self, results: list[Any]) -> None:
        self.results = list(results)
        self.sql: list[str] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.sql.append(sql)

    def fetchone(self) -> tuple[Any, ...]:
        return self.results.pop(0)

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.results.pop(0)


class _Conn:
    def __init__(self, results: list[Any]) -> None:
        self.cur = _Cur(results)

    def cursor(self) -> _Cur:
        return self.cur


@pytest.fixture(autouse=True)
def _no_cohort(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fr, "_scope_params", lambda cohort, state, conn: (None, None, None))


@pytest.mark.parametrize("stage", ["reports_light", "reports_full"])
def test_report_stages_read_their_own_column_as_one_group(stage: str) -> None:
    col = fr.STAGE_ERROR_COLUMN[stage]
    rows = [
        ("Could not parse meeting JSON (expected meeting + decisions[])", 7, "Could not parse meeting JSON (expected meeting + decisions[])", "v1"),
        ("prompt is #,# tokens, over the #,#-token price tier", 3, "prompt is 210,442 tokens, over the 200,000-token price tier", "v2"),
    ]
    conn = _Conn([(10,), rows])
    out = fr.failure_reasons(conn, stage=stage, cohort=None, state=None)
    assert out["total"] == 10
    assert all(f"y.{col} IS NOT NULL" in sql for sql in conn.cur.sql)
    assert "transcript_file_error" not in " ".join(conn.cur.sql)
    [group] = out["groups"]
    assert group["key"] == stage and group["retryable"] is False
    assert group["count"] == 10 and [r["count"] for r in group["reasons"]] == [7, 3]
    assert group["reasons"][1]["example"].startswith("prompt is 210,442")
    assert group["reasons"][0]["reason_id"] == fr.reason_id(rows[0][0])
    assert group["advice"] == fr.STAGE_WHERE_TO_LOOK[stage]


@pytest.mark.parametrize("stage", ["analyses_light", "analyses_full"])
def test_analysis_stages_are_grouped_by_reason_with_how_to_retry(stage: str) -> None:
    col = fr.STAGE_ERROR_COLUMN[stage]
    caveat = "Video not directly accessible; analysis based on transcript captions only."
    peer = "peer closed connection without sending complete message body (incomplete chunked read)"
    promo = "The provided transcript is a promotional video and does not contain any governance meeting discussions."
    rows = [
        ("Could not parse meeting JSON (expected meeting + decisions[])", 7, "Could not parse meeting JSON (expected meeting + decisions[])", "v1"),
        ("prompt is #,# tokens, over the #,#-token price tier", 3, "prompt is 210,442 tokens, over the 200,000-token price tier", "v2"),
        (caveat, 5, caveat, "v3"),
        (peer, 2, peer, "v4"),
        ("No decisions or uncontested items extracted from transcript.", 1, "No decisions or uncontested items extracted from transcript.", "v5"),
        (promo, 1, promo, "v6"),
    ]
    conn = _Conn([(19,), rows])
    out = fr.failure_reasons(conn, stage=stage, cohort=None, state=None)
    assert out["total"] == 19 and all(f"y.{col} IS NOT NULL" in sql for sql in conn.cur.sql)
    groups = {g["key"]: g for g in out["groups"]}
    assert sum(g["count"] for g in out["groups"]) == 19
    assert {k: (g["count"], g["retryable"], g["retry_how"]) for k, g in groups.items()} == {
        "parse_failed": (7, True, "rerun_cli"),
        "model_note": (5, True, "restamp_cli"),
        "over_tier": (3, True, "rerun_cli"),
        "network": (2, True, "rerun_cli"),
        "no_items": (1, True, "restamp_cli"),
        "not_a_meeting": (1, False, ""),
    }
    assert out["groups"][0]["key"] == "parse_failed"  # biggest first
    assert groups["over_tier"]["reasons"][0]["example"].startswith("prompt is 210,442")


def test_analysis_grid_rows_carry_the_reason_group() -> None:
    caveat = "Video not directly accessible; analysis based on transcript captions only."
    row = ("v1", "Council", "j_1", "J", "AL", "", "", None, "", caveat, None, None)
    conn = _Conn([(1,), [row]])
    out = fr.failure_grid(conn, stage="analyses_light", cohort=None, state=None)
    [r] = out["rows"]
    assert r["group"] == "model_note" and r["retryable"] is True and r["retry_how"] == "restamp_cli"
    with pytest.raises(ValueError):
        fr.failure_grid(_Conn([]), stage="analyses_light", cohort=None, state=None, group="bot_block")


def test_caption_stages_keep_their_cause_groups() -> None:
    conn = _Conn([(1,), [("Sign in to confirm you're not a bot", 1, "Sign in to confirm you're not a bot", "v1")]])
    out = fr.failure_reasons(conn, stage="transcripts", cohort=None, state=None)
    assert "y.transcript_file_error IS NOT NULL" in conn.cur.sql[0]
    assert out["groups"] and out["groups"][0]["key"] != "transcripts"


def test_no_analysis_failures_gives_no_groups() -> None:
    out = fr.failure_reasons(_Conn([(0,), []]), stage="analyses_light", cohort=None, state=None)
    assert out["total"] == 0 and out["groups"] == []


def test_rows_behind_a_reason_read_the_stage_column() -> None:
    conn = _Conn([(1,), [("v1", "Council", "j_1", "J", "AL", "Could not parse meeting JSON")]])
    out = fr.failure_rows(conn, stage="reports_light", cohort=None, state=None, reason_id="a" * 32)
    assert out["total"] == 1 and out["rows"][0]["error"] == "Could not parse meeting JSON"
    assert all("policy_report_error" in sql for sql in conn.cur.sql)


def test_retry_stays_caption_only() -> None:
    assert fr.STAGES == ("videos", "transcripts")
    assert set(fr.GRID_STAGES) >= {"analyses_light", "reports_light", "analyses_full", "reports_full"}


def test_routes_read_every_stage_but_retry_only_captions() -> None:
    from fastapi import HTTPException

    from api.routes.batch_jobs import _failure_stage

    assert _failure_stage("Analyses_Light") == "analyses_light"
    assert _failure_stage("reports_full") == "reports_full"
    assert _failure_stage("transcripts", retry=True) == "transcripts"
    with pytest.raises(HTTPException) as e:
        _failure_stage("analyses_light", retry=True)
    assert e.value.status_code == 422
    with pytest.raises(HTTPException):
        _failure_stage("bogus")
