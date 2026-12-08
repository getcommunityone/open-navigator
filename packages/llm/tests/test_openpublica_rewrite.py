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


def test_house_numbers_are_stripped_keeping_the_street() -> None:
    cases = {
        "Rezone 0.08 acres at 1800 Whipple Drive from R-5 to PR": "Rezone 0.08 acres at Whipple Drive from R-5 to PR",
        "cases at 2602 Bayshore Blvd and 1209 Royal Oak Dr, fines paid": "cases at Bayshore Blvd and Royal Oak Dr, fines paid",
        "homes at 916/926 East 19th Street": "homes at East 19th Street",
        "the residence at 5441 Pleasant Drive": "the residence at Pleasant Drive",
        "a lot at 402 Clay Street SE": "a lot at Clay Street SE",
    }
    for before, after in cases.items():
        assert rw.strip_house_numbers(before)[0] == after


def test_numbers_that_are_not_house_numbers_stay() -> None:
    for text in ("Approved 12 contracts", "(vote 5-2, as reported)", "$3 million for library materials", "Ordinance 9708 adopted", "3 Court Street cases heard"):
        assert rw.strip_house_numbers(text) == (text, 0)


def test_result_row_strips_house_numbers() -> None:
    row = rw.result_row(_result("succeeded", text="A variance at 1140 Ohio Street approved."), batch_id="b", version="v")
    assert row["summary_text"] == "A variance at Ohio Street approved."
    assert row["house_numbers_removed"] == 1


def test_split_requests_respects_size_and_count() -> None:
    reqs = rw.build_requests([{**ROW, "meeting_id": f"m{i}"} for i in range(10)], "P" * 1000)
    one = len(__import__("json").dumps(reqs[0]).encode())
    by_size = rw.split_requests(reqs, max_bytes=one * 3, max_requests=100)
    assert [len(b) for b in by_size] == [3, 3, 3, 1]
    by_count = rw.split_requests(reqs, max_bytes=10**9, max_requests=4)
    assert [len(b) for b in by_count] == [4, 4, 2]
    assert [r["custom_id"] for b in by_size for r in b] == [f"m{i}" for i in range(10)]
    assert rw.split_requests([]) == []


def test_select_sql_skips_meetings_in_uncollected_batches() -> None:
    sql = rw.select_sql("v1", table_exists=True)
    assert "collected_at IS NULL" in sql and "ANY(b.meeting_ids)" in sql
    assert "meeting_ids text[]" in rw.CREATE_SQL
