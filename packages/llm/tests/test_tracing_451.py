"""MLflow tracing of transcript analysis (#451): one trace per meeting, IDs and sizes only, no credentials."""

from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace

import pytest
from llm import tracing


def test_safe_attributes_drops_credentials_and_keeps_token_counts():
    out = tracing.safe_attributes(
        {
            "api_key": "AIza-secret",
            "GEMINI_API_KEY": "x",
            "auth_token": "t",
            "password": "p",
            "model": "gemini-3-flash",
            "usage": {
                "prompt_tokens": 1200,
                "completion_tokens": 300,
                "access_token": "no",
            },
            "segments": [{"text": "hello"}],
            "title": "x" * 500,
            "ok": True,
        }
    )
    assert "api_key" not in out and "GEMINI_API_KEY" not in out
    assert "auth_token" not in out and "password" not in out
    assert "usage.access_token" not in out
    assert out["usage.prompt_tokens"] == 1200 and out["usage.completion_tokens"] == 300
    assert out["model"] == "gemini-3-flash" and out["ok"] is True
    assert "segments" not in out  # lists never ride along
    assert len(out["title"]) <= 201


def test_tracing_off_is_a_no_op(monkeypatch):
    monkeypatch.setenv("LLM_TRACING", "0")
    assert not tracing.tracing_enabled()
    with tracing.meeting_trace("vid1") as root:
        with tracing.span("llm_call") as child:
            child.set(model="m")
            child.set_text("response", "text")
        assert root.trace_id is None
    assert tracing.with_trace_id({"chunked": {"n": 2}}, None) == {"chunked": {"n": 2}}
    assert tracing.with_trace_id(None, None) is None


def test_with_trace_id_adds_meta_key():
    assert tracing.with_trace_id(None, "tr-1") == {"mlflow_trace_id": "tr-1"}
    base = {"chunked": True}
    merged = tracing.with_trace_id(base, "tr-2")
    assert merged == {"chunked": True, "mlflow_trace_id": "tr-2"}
    assert base == {"chunked": True}  # caller's dict untouched


def test_exception_inside_span_is_reraised(monkeypatch):
    monkeypatch.setenv("LLM_TRACING", "0")
    with pytest.raises(ValueError), tracing.meeting_trace("vid"):
        raise ValueError("boom")


@pytest.fixture
def mlflow_store(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.setenv("LLM_TRACING", "1")
    monkeypatch.delenv("LLM_TRACE_TEXT", raising=False)
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    # Trace artifacts go under the experiment's artifact location (./mlruns by default): keep them in tmp_path.
    exp_id = mlflow.create_experiment("llm-tracing-test", artifact_location=(tmp_path / "artifacts").as_uri())
    mlflow.set_experiment(experiment_id=exp_id)
    yield mlflow
    mlflow.set_tracking_uri(None)


def _persisted(mlflow, trace_id):
    mlflow.flush_trace_async_logging()
    return mlflow.get_trace(trace_id)


def test_one_trace_per_meeting_with_step_spans_and_no_text(mlflow_store):
    mlflow = mlflow_store
    with tracing.meeting_trace("vidA", jurisdiction_id="j1") as root:
        with tracing.span("transcript_load") as load:
            load.set_text("transcript", "a public meeting transcript")
        with tracing.span("llm_call", model="gemini-x", api_key="never") as call:
            call.set(usage={"prompt_tokens": 10, "completion_tokens": 5})
            call.set_text("response", '{"decisions": []}')
        trace_id = root.trace_id
    assert trace_id
    trace = _persisted(mlflow, trace_id)
    names = sorted(s.name for s in trace.data.spans)
    assert names == ["llm_call", "transcript_analysis", "transcript_load"]
    by_name = {s.name: s for s in trace.data.spans}
    assert by_name["transcript_analysis"].attributes["video_id"] == "vidA"
    call_attrs = by_name["llm_call"].attributes
    assert call_attrs["model"] == "gemini-x"
    assert call_attrs["usage.prompt_tokens"] == 10
    assert "api_key" not in call_attrs
    assert call_attrs["response_chars"] == len('{"decisions": []}')
    assert "response" not in call_attrs  # text only with LLM_TRACE_TEXT=1
    assert by_name["transcript_load"].attributes["transcript_chars"] == len(
        "a public meeting transcript"
    )


def test_trace_text_opt_in(mlflow_store, monkeypatch):
    monkeypatch.setenv("LLM_TRACE_TEXT", "1")
    with tracing.meeting_trace("vidB") as root:
        root.set_text("response", "full text")
        trace_id = root.trace_id
    trace = _persisted(mlflow_store, trace_id)
    assert trace.data.spans[0].attributes["response"] == "full text"


def _fake_request(tmp_path: Path):
    from llm.gemini import meeting_transcript_policy as mtp

    prompt = tmp_path / "prompt.md"
    prompt.write_text("prompt", encoding="utf-8")
    video = SimpleNamespace(
        video_id="vidC", jurisdiction_id="j9", title="Council", event_date="2026-01-02"
    )
    return mtp, SimpleNamespace(
        video=video,
        model="gemini-test",
        user_message="msg",
        prompt_path=prompt,
        transcript_block="transcript text",
        transcript_meta={"source": "captions"},
        agenda_blocks=[],
        state_code="AL",
        out_dir=tmp_path,
    )


def _run_process_one_video(tmp_path, monkeypatch):
    mtp, request = _fake_request(tmp_path)
    saved = {}

    monkeypatch.setattr(mtp, "prepare_part1_request", lambda *a, **k: request)
    monkeypatch.setattr(
        mtp,
        "call_part1_maybe_chunked",
        lambda req, args, key: ('{"decisions": []}', {"prompt_tokens": 7}, None),
    )

    def fake_save(req, text, args, **kwargs):
        saved.update(kwargs)
        return tmp_path / "analysis.json"

    monkeypatch.setattr(mtp, "save_part1_response", fake_save)
    args = argparse.Namespace(transcript_only=False, run_part_2=False)
    out = mtp.process_one_video(
        request.video, args, speaker_hints="", known=[], api_key="secret-key"
    )
    assert out == tmp_path / "analysis.json"
    return mtp, saved


def test_process_one_video_writes_trace_id_to_meta(mlflow_store, tmp_path, monkeypatch):
    _, saved = _run_process_one_video(tmp_path, monkeypatch)
    trace_id = saved["extra_meta"]["mlflow_trace_id"]
    trace = _persisted(mlflow_store, trace_id)
    names = sorted(s.name for s in trace.data.spans)
    assert names == [
        "llm_call",
        "parse_and_save",
        "transcript_analysis",
        "transcript_load",
    ]
    for s in trace.data.spans:
        assert "secret-key" not in str(s.attributes)
    llm = next(s for s in trace.data.spans if s.name == "llm_call")
    assert llm.attributes["model"] == "gemini-test"
    assert llm.attributes["prompt_sha256"]
    assert llm.attributes["usage.prompt_tokens"] == 7


def test_process_one_video_without_tracing_adds_no_meta(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_TRACING", "0")
    _, saved = _run_process_one_video(tmp_path, monkeypatch)
    assert "extra_meta" not in saved
