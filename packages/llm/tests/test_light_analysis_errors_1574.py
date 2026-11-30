"""#1574: what the light analysis does with each failure the Batch Job Status page showed.

Model calls, the Anthropic client and the warehouse are stubbed. No network, no key, no billing.
"""

from __future__ import annotations

import json
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest
from llm.claude.text_client import ClaudePromptTooLongError
from llm.gemini import genai_text_client as gtc
from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini import part1_chunking as pc
from llm.gemini import persist_policy_analysis_bronze as ppab
from llm.gemini import restamp_policy_outcomes as rpo
from llm.gemini.browser_policy_analysis import VideoRow
from llm.gemini.part1_outcome import TRUNCATED_PREFIX

VIDEO = VideoRow(video_id="aaaaaaaaaaa", video_url="https://www.youtube.com/watch?v=aaaaaaaaaaa", title="Council",
                 last_updated=None, event_date="2026-11-03", audio_file_path=None,
                 jurisdiction_id="municipality_0155200", state_code="AL")  # fmt: skip
CAVEAT = "Video not directly accessible; analysis based on transcript captions only."


# --- (3) a connection dropped mid-stream is retried -----------------------------------------------
class _Stream:
    def __init__(self, outcome):
        self.outcome = outcome

    def __enter__(self):
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.outcome


def _message(text):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason="end_turn",
        stop_details=None,
        usage=SimpleNamespace(
            input_tokens=10,
            output_tokens=5,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
        ),
    )


@pytest.fixture
def claude_client(monkeypatch, tmp_path):
    import anthropic
    from llm.usage import calls

    holder = {"outcomes": []}

    def stream(**kwargs):
        return _Stream(holder["outcomes"].pop(0))

    client = SimpleNamespace(
        messages=SimpleNamespace(
            stream=stream, count_tokens=lambda **k: SimpleNamespace(input_tokens=1000)
        )
    )
    monkeypatch.setattr(anthropic, "Anthropic", lambda **k: client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "usage"))
    monkeypatch.setattr(calls, "append_row", lambda prefix, row, when=None: None)
    sleeps: list[float] = []
    monkeypatch.setattr(gtc.time, "sleep", sleeps.append)
    holder["sleeps"] = sleeps
    return holder


def _peer_closed():
    return httpx.RemoteProtocolError(
        "peer closed connection without sending complete message body (incomplete chunked read)"
    )


def test_mid_stream_drop_is_retried_with_backoff(claude_client):
    claude_client["outcomes"] = [_peer_closed(), _message('{"ok": 1}')]
    result = gtc.call_gemini_text(api_key="", model="claude-haiku-5-5", user_text="t")
    assert result.text == '{"ok": 1}'
    assert claude_client["sleeps"] == [2.0]


def test_mid_stream_drop_gives_up_after_three_attempts_with_a_network_reason(
    claude_client,
):
    claude_client["outcomes"] = [_peer_closed() for _ in range(3)]
    with pytest.raises(RuntimeError, match="peer closed connection") as info:
        gtc.call_gemini_text(api_key="", model="claude-haiku-5-5", user_text="t")
    assert claude_client["sleeps"] == [2.0, 4.0]
    from llm.gemini.part1_outcome import classify_analysis_error

    assert classify_analysis_error(str(info.value)) == "network"


def test_transport_errors_are_matched_by_family_not_by_copy():
    class RemoteProtocolError(
        Exception
    ):  # the SDK's vendored httpx2 raises its own class
        __module__ = "httpx2._exceptions"

    assert gtc.is_transient_transport_error(RemoteProtocolError("x"))
    assert gtc.is_transient_transport_error(httpx.ReadTimeout("x"))
    assert not gtc.is_transient_transport_error(ValueError("x"))
    assert not gtc.is_transient_transport_error(
        ClaudePromptTooLongError(150_000, 100_000)
    )


# --- (6) int(None): a NULL event_id is "no event", not a crash ------------------------------------
def test_resolve_event_id_for_null_event_id(monkeypatch):
    import psycopg2

    rows = iter([(None,), None, (42,)])

    class _Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a):
            pass

        def fetchone(self):
            return next(rows)

    conn = SimpleNamespace(cursor=lambda: _Cur(), close=lambda: None)
    monkeypatch.setattr(psycopg2, "connect", lambda url: conn)
    assert (
        ppab.resolve_event_id_for_video("postgresql://x", "SOhIAK0VxLM") is None
    )  # the traceback's row: (None,)
    assert ppab.resolve_event_id_for_video("postgresql://x", "SOhIAK0VxLM") is None
    assert ppab.resolve_event_id_for_video("postgresql://x", "SOhIAK0VxLM") == 42


# --- (2) a prompt over the price tier is split and merged -----------------------------------------
def _block(lines: int) -> str:
    body = "\n".join(
        f"[00:{i:02d}:00] Speaker {i % 3}: item {i} discussion text"
        for i in range(lines)
    )
    return (
        mtp.build_transcript_block(
            speaker_hints="HINTS", segments=[], source_note="captions"
        )
        + body
        + "\n"
    )


def test_split_keeps_the_prefix_and_every_line_once():
    block = _block(40)
    parts = pc.split_transcript_block(block, 3)
    assert len(parts) == 3
    assert all(p.startswith("HINTS") and "part " in p for p in parts)
    lines = [ln for p in parts for ln in pc.transcript_body(p)[1].strip().split("\n")]
    assert lines == pc.transcript_body(block)[1].strip().split("\n")


def test_chunks_needed_leaves_room_for_the_fixed_part():
    # 150k tokens over a 100k limit, the transcript is 90% of the prompt
    n = pc.chunks_needed(
        prompt_tokens=150_000, limit=100_000, prompt_chars=525_000, body_chars=472_500
    )
    assert n == 2
    assert (
        pc.chunks_needed(
            prompt_tokens=308_759,
            limit=100_000,
            prompt_chars=1_080_000,
            body_chars=1_040_000,
        )
        == 5
    )
    with pytest.raises(ValueError, match="without its transcript"):
        pc.chunks_needed(
            prompt_tokens=120_000,
            limit=100_000,
            prompt_chars=420_000,
            body_chars=10_000,
        )


def test_merge_renames_colliding_ids_and_dedupes_people():
    a = {
        "meeting": {"meeting_id": "m", "meeting_summary": "First half."},
        "people": [{"person_id": "P1", "full_name": "Mayor A."}],
        "decisions": [{"decision_id": "D1", "person_refs": ["P1"]}],
    }
    b = {
        "meeting": {"meeting_id": "m2", "meeting_summary": "Second half."},
        "people": [
            {"person_id": "P1", "full_name": "Clerk B."},
            {"person_id": "P2", "full_name": "mayor  a."},
        ],
        "decisions": [{"decision_id": "D1", "person_refs": ["P1", "P2"]}],
        "_note": CAVEAT,
    }
    merged = pc.merge_part1_analyses([a, b])
    assert merged["meeting"]["meeting_id"] == "m"
    assert merged["meeting"]["meeting_summary"] == "First half. Second half."
    assert [p["person_id"] for p in merged["people"]] == ["P1", "P1_p2"]
    assert [d["decision_id"] for d in merged["decisions"]] == ["D1", "D1_p2"]
    # part 2's own P1 (the clerk) became P1_p2; its P2 is the same mayor as part 1's P1
    assert merged["decisions"][1]["person_refs"] == ["P1_p2", "P1"]
    assert merged["_note"] == CAVEAT


def _request(tmp_path, block):
    prompt = tmp_path / "p.md"
    prompt.write_text("INSTRUCTIONS\n<transcript></transcript>", encoding="utf-8")
    msg = mtp.build_cacheable_part1_message(prompt.read_text(), block, VIDEO)
    return mtp.Part1Request(video=VIDEO, model="claude-haiku-5-5", user_message=msg, prompt_path=prompt,
                            transcript_block=block, transcript_meta={}, agenda_blocks=[], state_code="AL",
                            out_dir=tmp_path)  # fmt: skip


def _args(**kw):
    base = {
        "system_instruction": "",
        "temperature": 0.1,
        "max_output_tokens": 32000,
        "thinking_budget": 0,
        "thinking_level": "lowest",
        "no_json_mode": False,
        "chunk_prompt_tokens": 0,
    }
    base.update(kw)
    return SimpleNamespace(**base)


def _answer(i):
    return SimpleNamespace(
        text=json.dumps(
            {
                "meeting": {"meeting_id": "m", "meeting_summary": f"Part {i}."},
                "decisions": [{"decision_id": "D1", "headline": f"Item {i}"}],
            }
        ),
        usage=SimpleNamespace(
            as_dict=lambda: {"input_token_count": 100, "output_token_count": 10}
        ),
    )


def test_over_tier_prompt_is_chunked_and_merged(tmp_path, monkeypatch):
    request = _request(tmp_path, _block(60))
    sent: list[str] = []
    # A real refusal: the prompt as counted is 1.5x the limit.
    tokens = int(pc.estimate_tokens(request.user_message) * 1.5)

    def call(**kw):
        sent.append(kw["user_text"])
        if len(sent) == 1:
            raise ClaudePromptTooLongError(tokens, tokens * 2 // 3)
        return _answer(len(sent) - 1)

    monkeypatch.setattr(mtp, "call_gemini_text", call)
    text, usage, meta = mtp.call_part1_maybe_chunked(request, _args(), "")
    n = meta["chunked"]["chunks"]
    assert n >= 2 and len(sent) == 1 + n  # the refused prompt, then one call per part
    assert f"part 1 of {n}" in sent[1] and f"part {n} of {n}" in sent[-1]
    merged = json.loads(text)
    assert [d["headline"] for d in merged["decisions"]] == [
        f"Item {i}" for i in range(1, n + 1)
    ]
    assert [d["decision_id"] for d in merged["decisions"]][:2] == ["D1", "D1_p2"]
    assert usage == {"input_token_count": 100 * n, "output_token_count": 10 * n}


def test_chunk_prompt_tokens_splits_up_front(tmp_path, monkeypatch):
    request = _request(tmp_path, _block(200))
    sent: list[str] = []
    monkeypatch.setattr(
        mtp,
        "call_gemini_text",
        lambda **kw: sent.append(kw["user_text"]) or _answer(len(sent)),
    )
    budget = pc.estimate_tokens(request.user_message) // 2
    _, _, meta = mtp.call_part1_maybe_chunked(
        request, _args(chunk_prompt_tokens=budget), ""
    )
    assert meta["chunked"]["chunks"] >= 2 and len(sent) == meta["chunked"]["chunks"]
    assert all(pc.estimate_tokens(m) <= budget for m in sent)


def test_a_part_that_is_cut_off_reports_its_own_failure(tmp_path, monkeypatch):
    request = _request(tmp_path, _block(60))
    tokens = int(pc.estimate_tokens(request.user_message) * 1.5)
    calls: list[str] = []

    def call(**kw):
        calls.append(kw["user_text"])
        if len(calls) == 1:
            raise ClaudePromptTooLongError(tokens, tokens * 2 // 3)
        if "part 2 of" in kw["user_text"]:
            return SimpleNamespace(text='{"meeting": {"a', usage=None)
        return _answer(len(calls))

    monkeypatch.setattr(mtp, "call_gemini_text", call)
    text, _, meta = mtp.call_part1_maybe_chunked(request, _args(), "")
    assert text == '{"meeting": {"a' and meta["chunked"]["failed_part"] == 2


def test_prompt_that_fits_is_one_call(tmp_path, monkeypatch):
    request = _request(tmp_path, _block(5))
    monkeypatch.setattr(mtp, "call_gemini_text", lambda **kw: _answer(1))
    _, _, meta = mtp.call_part1_maybe_chunked(request, _args(), "")
    assert meta is None


# --- (1)(4)(5) saving: notes, empty meetings, failures, and who gets excluded ----------------------
@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(mtp, "_REPO_ROOT", tmp_path)
    events: list[dict] = []
    exclusions: list[str] = []
    monkeypatch.setattr(
        mtp,
        "_record_policy_event_safe",
        lambda vid, **kw: events.append({"video_id": vid, **kw}),
    )
    import llm.gemini.persist_policy_analysis_bronze as p
    import llm.gemini.policy_exclusions as pe

    monkeypatch.setattr(
        pe,
        "write_bronze_policy_exclusion",
        lambda url, **kw: exclusions.append(kw["video_id"]),
    )
    monkeypatch.setattr(p, "resolve_event_id_for_video", lambda url, vid: None)
    prompt = tmp_path / "prompts" / "p.md"
    prompt.parent.mkdir()
    prompt.write_text("x", encoding="utf-8")

    def run(text):
        path = mtp.save_transcript_policy_output(
            tmp_path / "cache", VIDEO, model="claude-haiku-5-5", response_text=text, prompt_path=prompt,
            transcript_meta={}, enrich_legislation=False, database_url="postgresql://stub", state_code="AL",
            record_db_events=True, defer_report_event=True,
        )  # fmt: skip
        return path, json.loads(path.read_text(encoding="utf-8"))

    return SimpleNamespace(run=run, events=events, exclusions=exclusions)


def _analysis_event(events):
    return next(e for e in events if e["stage"] == "analysis")


def test_caveat_with_decisions_is_saved_as_success(saved):
    text = json.dumps({"meeting": {"meeting_id": "m"}, "decisions": [{"decision_id": "D1", "headline": "Rezoning approved"}],
                       "_error": CAVEAT})  # fmt: skip
    _, payload = saved.run(text)
    assert "_error" not in payload and payload["analysis_note"] == CAVEAT
    assert _analysis_event(saved.events)["ok"] is True
    assert saved.exclusions == []


def test_empty_meeting_is_analyzed_with_no_items(saved):
    _, payload = saved.run(
        json.dumps(
            {"meeting": {"meeting_id": "m"}, "decisions": [], "uncontested_items": []}
        )
    )
    assert payload["_no_items"] is True and "_error" not in payload
    assert _analysis_event(saved.events)["ok"] is True
    assert saved.exclusions == []


def test_cut_off_reply_is_a_retryable_failure_that_keeps_the_transcript(saved):
    text = '```json\n{"meeting": {"meeting_id": "m"}, "decisions": [{"decision_id": "D1"}, {"decision_id": "D2", "head'
    path, payload = saved.run(text)
    assert (
        payload["_error"].startswith(TRUNCATED_PREFIX) and payload["_truncated"] is True
    )
    assert payload["salvaged_items"] == 2  # D1, and D2 up to its last complete field
    event = _analysis_event(saved.events)
    assert event["ok"] is False and event["error"].startswith(TRUNCATED_PREFIX)
    assert saved.exclusions == []  # the old pipeline wiped the transcript here
    raw = list((path.parent.parent / "04_runs").glob("*.response.txt"))
    assert len(raw) == 1 and raw[0].read_text(encoding="utf-8") == text


def test_only_a_not_a_meeting_verdict_excludes(saved):
    saved.run(
        '{"_not_a_meeting": true, "_error": "The recording is a promotional video."}'
    )
    assert saved.exclusions == ["aaaaaaaaaaa"]
    assert _analysis_event(saved.events)["error"].startswith(
        "Not a governance meeting: "
    )


def test_legacy_verdict_and_caveat_do_not_exclude_transcript(saved):
    saved.run(
        '{"_error": "The recording is a promotional video, not a governance meeting."}'
    )
    assert saved.exclusions == []
    _, payload = saved.run(
        '{"meeting": {}, "decisions": [], "_note": "This meeting quoted the words not a meeting."}'
    )
    assert payload["_no_items"] is True
    assert saved.exclusions == []


# --- the free restamp ------------------------------------------------------------------------------
def test_reassess_saved_analysis():
    kind, payload = rpo.reassess_saved_analysis(
        {
            "meeting": {"meeting_id": "m"},
            "decisions": [{"decision_id": "D1"}],
            "_error": CAVEAT,
        }
    )
    assert (
        kind == "ok" and payload["analysis_note"] == CAVEAT and "_error" not in payload
    )
    kind, payload = rpo.reassess_saved_analysis(
        {
            "meeting": {"meeting_id": "m"},
            "decisions": [],
            "_error": "No decisions or uncontested items extracted from transcript.",
        }
    )
    assert kind == "no_items" and payload["_no_items"] is True
    assert rpo.reassess_saved_analysis(
        {"_error": "Could not parse meeting JSON", "document1_excerpt": "{"}
    ) == ("unparsed", None)
    kind, payload = rpo.reassess_saved_analysis(
        {
            "meeting": {},
            "decisions": [],
            "_error": "The recording is a promotional video, not a governance meeting.",
        }
    )
    assert kind == "not_a_meeting" and payload is None


def test_process_rows_dry_run_writes_nothing_and_apply_requeues(tmp_path, monkeypatch):
    analysis = tmp_path / "AL" / "x" / "02_analysis" / "2026-01-01_Council.json"
    analysis.parent.mkdir(parents=True)
    analysis.write_text(
        json.dumps(
            {"_error": "Could not parse meeting JSON (expected meeting + decisions[])"}
        ),
        encoding="utf-8",
    )
    note_file = tmp_path / "AL" / "x" / "02_analysis" / "2026-01-02_Council.json"
    note_file.write_text(
        json.dumps(
            {"meeting": {"meeting_id": "m"}, "decisions": [{"d": 1}], "_error": CAVEAT}
        ),
        encoding="utf-8",
    )
    files = {"v1": analysis, "v2": note_file}
    monkeypatch.setattr(
        rpo, "find_analysis_file", lambda cache, row, tier: files.get(row["video_id"])
    )
    monkeypatch.setattr(
        rpo, "_restore_transcript", lambda conn, cache, row, apply: "restored"
    )
    stamped: list[str] = []
    monkeypatch.setattr(
        rpo, "_stamp_ok", lambda conn, row, path, tier: stamped.append(row["video_id"])
    )
    monkeypatch.setattr(
        rpo,
        "_clear_error",
        lambda conn, row, tier: stamped.append("clear:" + row["video_id"]),
    )
    rows = [
        {
            "video_id": "v1",
            "error": "Could not parse meeting JSON (expected meeting + decisions[])",
            "analyzed_at_set": False,
        },
        {"video_id": "v2", "error": CAVEAT, "analyzed_at_set": False},
        {
            "video_id": "v3",
            "error": "int() argument must be a string, a bytes-like object or a real number, not 'NoneType'",
            "analyzed_at_set": True,
        },
        {
            "video_id": "v4",
            "error": "prompt is 113,908 tokens, over the 100,000-token price tier",
            "analyzed_at_set": False,
        },
    ]
    dry = rpo.process_rows(
        None, rows, cache_dir=tmp_path, requeue=frozenset({"parse_failed"})
    )
    assert dry["groups"] == {
        "parse_failed": 1,
        "model_note": 1,
        "persist_failed": 1,
        "over_tier": 1,
    }
    assert dry["actions"]["parse_failed:requeue_move_failed_file"] == 1
    assert dry["actions"]["model_note:restamp_ok"] == 1
    assert analysis.is_file() and stamped == [] and "_error" in note_file.read_text()

    monkeypatch.setattr(rpo, "_claim_error", lambda conn, row, tier: True)
    rpo.process_rows(
        nullcontext(),
        rows,
        cache_dir=tmp_path,
        requeue=frozenset({"parse_failed"}),
        apply=True,
    )
    assert not analysis.exists()
    assert (
        tmp_path / "AL" / "x" / "04_runs" / "2026-01-01_Council.json.failed"
    ).is_file()
    assert json.loads(note_file.read_text())["analysis_note"] == CAVEAT
    assert stamped == ["v2", "clear:v3"]
