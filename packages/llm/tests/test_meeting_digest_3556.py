"""Meeting digest (#3556): prompt, schema, quote, privacy, cap and selection checks. No network, no database."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from llm.claude import meeting_digest as md


@pytest.fixture(scope="module")
def ctx():
    return md.load_context()


TRANSCRIPT = (
    "Good evening. Item four is the Flock camera contract. "
    "Commissioner Lee: These cameras have solved three car thefts this year and found a missing woman. "
    "Resident: I don’t want my car tracked every time I go to the store, that is a privacy problem for all of us. "
    "My address is 1800 Whipple Drive and I have lived here ten years. "
    "Another speaker: the data gets shared with agencies all over the country and nobody audits it. "
    "The motion carried 5-2."
)


def answer(statements, topics=("license-plate-readers",), **extra):
    data = {
        "summary": "The commission approved a license plate camera contract.",
        "is_public_meeting": True,
        "body": "County Commission",
        "decisions": [
            {"title": "Flock camera contract", "outcome": "passed", "vote": "5-2"}
        ],
        "topics": list(topics),
        "statements": statements,
    }
    data.update(extra)
    return data


def stmt(
    quote,
    side="for",
    speaker="Commissioner Lee",
    role="official",
    reason="fights-crime",
    cause="",
    moral="",
):
    return {
        "proposition_slug": "license-plate-readers.q-cameras",
        "side": side,
        "quote": quote,
        "speaker": speaker,
        "speaker_role": role,
        "reason_slug": reason,
        "cause": cause,
        "moral_evaluation": moral,
    }


# --- Seeds and prompt -------------------------------------------------------------------------------------------


def test_every_question_has_a_short_reason_list_ending_in_other(ctx):
    for q in ctx.seeds.questions:
        for side in md.SIDES:
            reasons = [r for r, _ in ctx.seeds.reasons[(q["proposition_slug"], side)]]
            assert reasons[-1] == "other"
            assert 2 <= len(reasons) - 1 <= 8, (q["proposition_slug"], side, reasons)


def test_system_prompt_lists_topics_questions_and_reasons(ctx):
    assert "{{" not in ctx.system
    assert "- data-centers: Data centers" in ctx.system
    assert (
        "- license-plate-readers.q-cameras (topic license-plate-readers): for = "
        in ctx.system
    )
    assert "records-everyone: Records everyone, not just suspects" in ctx.system
    assert len(ctx.seeds.active_topic_ids) == 8


def test_prompt_version_changes_with_the_prompt(ctx):
    v2 = md.prompt_version("2", ctx.system, ctx.schema)
    assert v2.startswith("digest-v2-") and v2 == ctx.version
    assert md.prompt_version("2", ctx.system + " ", ctx.schema) != v2
    assert md.prompt_version("2", ctx.system, ctx.schema, "claude-sonnet-5-5") != v2


def test_request_params_thinking_off_structured_output_cached_system(ctx):
    row = {
        "event_title": "Commission",
        "event_date": date(2026, 3, 1),
        "jurisdiction_name": "Gwinnett",
        "state": "GA",
    }
    p = md.request_params(row, "text", False, system=ctx.system, schema=ctx.schema)
    assert p["model"] == "claude-haiku-5-5"
    assert p["thinking"] == {"type": "disabled"}
    assert p["output_config"]["effort"] == "low"
    assert p["output_config"]["format"] == {"type": "json_schema", "schema": ctx.schema}
    assert p["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert p["system"][0]["text"] == ctx.system
    user = p["messages"][0]["content"]
    assert (
        "Date: 2026-03-01" in user
        and "Place: Gwinnett, GA" in user
        and "<transcript>\ntext\n" in user
    )
    assert "was cut" not in user
    assert (
        "was cut"
        in md.request_params(row, "t", True, system=ctx.system, schema=ctx.schema)[
            "messages"
        ][0]["content"]
    )


def test_custom_id_round_trip():
    for i in (0, 123456789012345, -42):
        cid = md.custom_id(i)
        assert len(cid) <= 64 and cid.replace("_", "").replace("-", "").isalnum()
        assert md.event_document_id_of(cid) == i


# --- Long transcripts -------------------------------------------------------------------------------------------


def test_short_transcript_is_sent_whole_and_never_counted():
    def boom(_):
        raise AssertionError("must not count")

    assert md.fit_transcript("a b c", boom) == ("a b c", False)


def test_long_transcript_is_cut_to_the_token_budget():
    text = "word " * 200_000  # 1,000,000 characters

    def count(t):
        return len(t) // 3  # 3 characters per token

    cut, truncated = md.fit_transcript(text, count, budget=90_000)
    assert truncated and count(cut) <= 90_000 and text.startswith(cut)


def test_long_transcript_without_a_counter_is_cut_at_the_safe_length():
    cut, truncated = md.fit_transcript("x " * md.SAFE_CHARS)
    assert truncated and len(cut) <= md.SAFE_CHARS


# --- Schema and checks ------------------------------------------------------------------------------------------


def test_schema_accepts_a_good_answer_and_rejects_bad_ones(ctx):
    good = answer([stmt("These cameras have solved three car thefts this year")])
    assert md.schema_errors(good, ctx.schema) == []
    assert md.schema_errors(answer([], topics=("not-a-topic",)), ctx.schema)
    assert md.schema_errors({**good, "extra": 1}, ctx.schema)
    bad_side = answer(
        [stmt("These cameras have solved three car thefts", side="maybe")]
    )
    assert md.schema_errors(bad_side, ctx.schema)
    assert md.schema_errors(
        {k: v for k, v in good.items() if k != "summary"}, ctx.schema
    )


def test_quote_is_verbatim_after_whitespace_and_quote_mark_normalisation():
    norm = md.norm_ws(TRANSCRIPT)
    assert md.quote_in_transcript(
        "I don't want my car   tracked every time I go to the store", norm
    )
    assert md.quote_in_transcript(
        md.strip_quote("“These cameras have solved three car thefts”"), norm
    )
    assert not md.quote_in_transcript("These cameras have solved four car thefts", norm)
    assert not md.quote_in_transcript("", norm)


@pytest.mark.parametrize(
    ("heard", "role", "stored"),
    [
        ("Jordan Sample", "resident", "Jordan S."),
        ("Mary Ann Smith Jr.", "unknown", "Mary S."),
        ("Jordan S.", "resident", "Jordan S."),
        ("Mr. Smith", "resident", "a resident"),
        ("Jordan", "resident", "a resident"),
        ("a woman from Elm Street", "resident", "a resident"),
        ("", "resident", "a resident"),
        ("Commissioner Jane Lee", "official", "Commissioner Jane Lee"),
        ("the city engineer", "staff", "the city engineer"),
        ("a high school student", "resident", None),
        ("Emma, a 5th grader", "resident", None),
    ],
)
def test_privacy_guard_on_speakers(heard, role, stored):
    assert md.clean_speaker(heard, role) == stored


def test_clean_digest_keeps_checked_statements_only(ctx):
    data = answer(
        [
            stmt("These cameras have solved three car thefts this year"),
            stmt(
                "I don't want my car tracked every time I go to the store",
                side="against",
                speaker="Jordan Sample",
                role="resident",
                reason="records-everyone",
            ),
            stmt(
                "These cameras stopped every crime in the county", reason="fights-crime"
            ),  # not in the transcript
            stmt(
                "My address is 1800 Whipple Drive and I have lived here",
                side="against",
                role="resident",
                reason="records-everyone",
            ),  # house number
            stmt(
                "the data gets shared with agencies all over the country",
                side="against",
                speaker="a student",
                role="resident",
                reason="data-sharing",
            ),  # minor
            stmt("nobody audits it", side="against", reason="errors-bias"),  # too short
            stmt("a missing woman", reason="finds-missing"),  # too short (3 words)
            stmt(
                "Good evening. Item four is the Flock camera contract",
                reason="records-everyone",
            ),  # reason of the other side
            stmt(
                "These cameras have solved three car thefts", reason="fights-crime"
            ),  # third FOR
        ],
        topics=(),
    )
    cleaned, checks = md.clean_digest(data, TRANSCRIPT, ctx.seeds)
    kept = [(s["side"], s["speaker"], s["reason_slug"]) for s in cleaned["statements"]]
    assert kept == [
        ("for", "Commissioner Lee", "fights-crime"),
        ("against", "Jordan S.", "records-everyone"),
        ("for", "Commissioner Lee", "other"),
    ]
    assert checks == {
        "quote_not_verbatim": 1,
        "quote_privacy": 1,
        "speaker_minor": 1,
        "quote_too_short": 2,
        "speaker_shortened": 1,
        "reason_set_to_other": 1,
        "statement_over_limit": 1,
    }
    assert cleaned["topics"] == [
        "license-plate-readers"
    ]  # a side taken implies its topic
    assert all(
        s["topic_query_id"] == "license-plate-readers" for s in cleaned["statements"]
    )
    assert all(
        s["start_seconds"] is None for s in cleaned["statements"]
    )  # no caption timestamps


def test_clean_digest_cuts_long_summary_and_finds_start_seconds(ctx):
    segments = [
        {"start": 0.0, "text": "Good evening."},
        {"start": 95.4, "text": "These cameras have solved three car thefts this year"},
    ]
    data = answer(
        [stmt("These cameras have solved three car thefts this year")],
        summary="word " * 100,
    )
    cleaned, checks = md.clean_digest(
        data,
        "Good evening. These cameras have solved three car thefts this year",
        ctx.seeds,
        segments,
    )
    assert (
        len(cleaned["summary"].split()) == md.SUMMARY_MAX_WORDS
        and checks["summary_cut"] == 1
    )
    assert cleaned["statements"][0]["start_seconds"] == 95


def test_cause_and_judgment_are_kept_with_a_checked_quote_only(ctx):
    """#3595: a statement carries the speaker's cause and moral evaluation; empty is null, a redaction is dropped, and a
    statement dropped for its quote takes both with it."""
    data = answer(
        [
            stmt(
                "These cameras have solved three car thefts this year",
                cause="The cameras help police find stolen cars.",
                moral="Catching people who commit crimes keeps us safe.",
            ),
            stmt(
                "I don't want my car tracked every time I go to the store",
                side="against",
                speaker="Jordan Sample",
                role="resident",
                reason="records-everyone",
                cause="",
                moral="[name] thinks tracking is wrong.",
            ),
            stmt(
                "These cameras stopped every crime in the county",
                cause="Cameras stop crime.",
                moral="Cameras are good.",
            ),  # not in the transcript
        ],
    )
    assert md.schema_errors(data, ctx.schema) == []
    cleaned, checks = md.clean_digest(data, TRANSCRIPT, ctx.seeds)
    by_side = {s["side"]: s for s in cleaned["statements"]}
    assert len(cleaned["statements"]) == 2
    assert by_side["for"]["cause"] == "The cameras help police find stolen cars."
    assert (
        by_side["for"]["moral_evaluation"]
        == "Catching people who commit crimes keeps us safe."
    )
    assert (
        by_side["against"]["cause"] is None
        and by_side["against"]["moral_evaluation"] is None
    )
    assert checks["frame_text_dropped"] == 1 and checks["quote_not_verbatim"] == 1


def test_prompt_file_is_version_2_and_asks_for_cause_and_judgment(ctx):
    version, body = md.load_template()
    assert version == "2"
    assert "`cause`" in body and "`moral_evaluation`" in body
    assert "Never add a judgment" in body
    assert ctx.version.startswith("digest-v2-")


def test_quote_over_280_characters_is_dropped(ctx):
    long_quote = "a b c d " * 40
    cleaned, checks = md.clean_digest(answer([stmt(long_quote)]), long_quote, ctx.seeds)
    assert cleaned["statements"] == [] and checks["quote_too_long"] == 1


# --- Cost and cap -----------------------------------------------------------------------------------------------

RATES = {"input": 0.05, "output": 0.25, "cache_read": 0.005, "cache_write": 0.0625}


def test_batch_rates_come_from_prices_yaml():
    assert md.batch_rates("claude-haiku-5-5") == RATES


def test_projection_prices_system_prompt_as_a_cache_write():
    usd = md.projected_usd(
        3_100_000,
        system_tokens=10_000,
        rates=RATES,
        output_tokens=1_000,
        chars_per_token=3.1,
    )
    expected = (
        (90_000 + md.HEADER_TOKENS) * 0.05 + 10_000 * 0.0625 + 1_000 * 0.25
    ) / 1e6  # cut at the budget
    assert usd == pytest.approx(expected)
    cached = md.projected_usd(
        31_000, system_tokens=10_000, rates=RATES, system_rate=RATES["cache_read"]
    )
    assert cached < md.projected_usd(31_000, system_tokens=10_000, rates=RATES)


def test_cap_guard_refuses_a_batch_that_would_pass_the_cap():
    md.check_cap(projected=4.0, committed=1.0, cap_usd=5.0)
    with pytest.raises(md.CapExceeded):
        md.check_cap(projected=4.01, committed=1.0, cap_usd=5.0)


def test_plan_batches_stops_at_the_cap_and_splits_by_count_and_bytes():
    items = [
        md.Planned(row={"event_document_id": i}, usd=1.0, approx_bytes=40)
        for i in range(10)
    ]
    batches, stopped = md.plan_batches(
        items, committed=2.0, cap_usd=9.5, max_requests=3, max_bytes=100
    )
    assert stopped and sum(len(b) for b in batches) == 7
    assert [len(b) for b in batches] == [
        2,
        2,
        2,
        1,
    ]  # 100 bytes holds two 40-byte requests
    batches, stopped = md.plan_batches(
        items, committed=0, cap_usd=100, max_requests=4, max_bytes=10_000
    )
    assert not stopped and [len(b) for b in batches] == [4, 4, 2]


# --- Selection --------------------------------------------------------------------------------------------------


def test_selection_sql_default_skips_summarized_and_orders_newest_year_topics_first():
    sql, params = md.build_select_sql(
        version="digest-v1-x", active_topic_ids=[1, 2], limit=500
    )
    assert "FROM public.event_documents d" in sql
    assert (
        "summarized" in sql
        and "meeting_openpublica" in sql
        and "meeting_headline" in sql
    )
    assert (
        "ORDER BY extract(year FROM d.event_date) DESC NULLS LAST, (a.video_id IS NOT NULL) DESC"
        in sql
    )
    assert (
        params["active"] == [1, 2]
        and params["limit"] == 500
        and params["version"] == "digest-v1-x"
    )
    assert set(params["unbilled"]) == {"errored", "expired", "canceled"}
    assert "since" not in params and "state" not in params
    assert (
        "collected_at IS NULL" in sql
    )  # meetings in an uncollected batch are never sent twice


def test_selection_sql_filters():
    sql, params = md.build_select_sql(
        version="v",
        active_topic_ids=[],
        limit=10,
        since=date(2026, 1, 1),
        state=" ga ",
        include_summarized=True,
    )
    assert "d.event_date >= %(since)s" in sql and params["since"] == date(2026, 1, 1)
    assert "d.state_code = %(state)s" in sql and params["state"] == "GA"
    assert "meeting_openpublica" not in sql


# --- Batch results ----------------------------------------------------------------------------------------------


def _result(doc_id, kind="succeeded", text="", stop="end_turn"):
    usage = SimpleNamespace(
        input_tokens=20_000,
        cache_read_input_tokens=9_000,
        cache_creation_input_tokens=0,
        output_tokens=800,
    )
    msg = SimpleNamespace(
        model="claude-haiku-5-5",
        usage=usage,
        stop_reason=stop,
        content=[SimpleNamespace(type="text", text=text)],
    )
    res = SimpleNamespace(
        type=kind,
        message=msg,
        error=SimpleNamespace(error=SimpleNamespace(type="api_error", message="boom")),
    )
    return SimpleNamespace(custom_id=md.custom_id(doc_id), result=res)


def test_result_row_ok_is_checked_and_priced_at_batch_rates(ctx):
    text = json.dumps(
        answer([stmt("These cameras have solved three car thefts this year")])
    )
    row, usage = md.result_row(
        _result(7, text=text),
        batch_id="b1",
        version=ctx.version,
        model=md.MODEL,
        text_row={"video_id": "abc", "content": TRANSCRIPT, "segments": None},
        seeds=ctx.seeds,
        schema=ctx.schema,
        truncated=False,
    )
    assert (
        row["status"] == "ok"
        and row["event_document_id"] == 7
        and row["video_id"] == "abc"
    )
    assert json.loads(row["json"])["statements"][0]["speaker"] == "Commissioner Lee"
    assert row["input_tokens"] == 29_000 and row["cache_read_tokens"] == 9_000
    assert row["cost_usd"] == pytest.approx(
        (20_000 * 0.05 + 9_000 * 0.005 + 800 * 0.25) / 1e6, abs=1e-5
    )  # cost_usd rounds to 5 places
    assert usage is not None


def test_result_row_failures_keep_no_digest(ctx):
    common = {
        "batch_id": "b",
        "version": "v",
        "model": md.MODEL,
        "seeds": ctx.seeds,
        "schema": ctx.schema,
        "truncated": True,
    }
    text_row = {"video_id": "abc", "content": TRANSCRIPT}
    row, _ = md.result_row(
        _result(1, text="{}", stop="max_tokens"), text_row=text_row, **common
    )
    assert row["status"] == "max_tokens" and row["json"] is None and row["truncated"]
    row, _ = md.result_row(_result(1, text="not json"), text_row=text_row, **common)
    assert row["status"] == "invalid" and row["json"] is None
    row, _ = md.result_row(
        _result(1, text='{"summary": "x"}'), text_row=text_row, **common
    )
    assert row["status"] == "invalid" and "required" in row["error"]
    row, usage = md.result_row(_result(1, kind="errored"), text_row=text_row, **common)
    assert (
        row["status"] == "errored"
        and usage is None
        and row["cost_usd"] is None
        and "boom" in row["error"]
    )


def test_submit_requires_a_cap():
    with pytest.raises(SystemExit):
        md.build_parser().parse_args(["submit", "--limit", "5"])
