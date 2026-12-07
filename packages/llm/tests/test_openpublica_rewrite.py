"""Haiku batch rewrite of Open Publica summaries (#2246): requests, prompt rules and result rows. No network."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace as NS

from llm.openpublica import rewrite as rw

ROW = {
    "meeting_id": "6af7d55d9ae107d1630cce08",
    "title": "Jersey City Council Regular Meeting",
    "meeting_date": date(2026, 11, 9),
    "category_name": "City Council",
    "summary": "# Title\n\nThe council adopted an ordinance (vote 7-2).",
    "city": "Jersey City",
    "state": "NJ",
    "government_name": "Jersey City",
}


def test_prompt_exists_and_carries_the_privacy_rules() -> None:
    prompt = rw.load_prompt()
    for rule in ("Never name a resident", "Never write a street number", "Never name or describe a child", "as reported"):
        assert rule in prompt


def test_prompt_version_changes_with_prompt_or_model() -> None:
    assert rw.prompt_version("a") != rw.prompt_version("b")
    assert rw.prompt_version("a") != rw.prompt_version("a", model="other")
    assert len(rw.prompt_version("a")) == 12


def test_request_sends_summary_and_details_never_a_transcript() -> None:
    req = rw.build_requests([ROW], "PROMPT")[0]
    assert req["custom_id"] == ROW["meeting_id"]
    p = req["params"]
    assert p["model"] == "claude-haiku-5-5"
    assert p["system"] == "PROMPT"
    assert p["thinking"] == {"type": "disabled"}
    assert p["max_tokens"] == rw.MAX_TOKENS
    msg = p["messages"][0]["content"]
    assert "2026-11-09" in msg and "Jersey City, NJ" in msg and "City Council" in msg
    assert "<source>" in msg and "vote 7-2" in msg


def _result(type_: str, *, text: str = "", stop: str = "end_turn") -> NS:
    if type_ == "succeeded":
        msg = NS(
            model="claude-haiku-5-5",
            stop_reason=stop,
            content=[NS(type="text", text=text)],
            usage=NS(input_tokens=1800, output_tokens=300),
        )
        return NS(custom_id="m1", result=NS(type="succeeded", message=msg))
    if type_ == "errored":
        return NS(custom_id="m1", result=NS(type="errored", error=NS(error=NS(type="overloaded_error", message="busy"))))
    return NS(custom_id="m1", result=NS(type=type_))


def test_succeeded_result_keeps_text_and_usage() -> None:
    row = rw.result_row(_result("succeeded", text=" Our summary. "), batch_id="b1", version="v1")
    assert row["status"] == "ok" and row["summary_text"] == "Our summary."
    assert (row["input_tokens"], row["output_tokens"]) == (1800, 300)
    assert rw.usage_of(row).total_token_count == 2100


def test_cut_off_or_refused_answers_keep_no_text() -> None:
    assert rw.result_row(_result("succeeded", text="half", stop="max_tokens"), batch_id="b", version="v")[
        "status"
    ] == "max_tokens"
    refused = rw.result_row(_result("succeeded", text="", stop="refusal"), batch_id="b", version="v")
    assert refused["status"] == "refused" and refused["summary_text"] is None


def test_errored_and_expired_results() -> None:
    err = rw.result_row(_result("errored"), batch_id="b", version="v")
    assert err["status"] == "errored" and "overloaded_error" in err["error"]
    assert rw.result_row(_result("expired"), batch_id="b", version="v")["status"] == "expired"


def test_select_sql_retries_only_failed_rewrites() -> None:
    sql = rw.select_sql("v1", table_exists=True)
    assert "r.status = 'ok'" in sql
    assert "NOT EXISTS" not in rw.select_sql("v1", table_exists=False)
