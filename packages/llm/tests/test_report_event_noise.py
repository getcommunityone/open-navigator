"""Report stamps are written only for a report that was asked for (#1570). No network, no database."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

pytest.importorskip("google.genai")

from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini.browser_policy_analysis import VideoRow

VIDEO = VideoRow(video_id="aaaaaaaaaaa", video_url="https://www.youtube.com/watch?v=aaaaaaaaaaa", title="Council",
                 last_updated=None, event_date="2026-11-03", audio_file_path=None,
                 jurisdiction_id="municipality_0155200", state_code="AL")  # fmt: skip

PART1_JSON = json.dumps({"meeting": {"title": "Council"}, "decisions": [{"statement": "Approved the agenda"}]})


@pytest.fixture()
def stamps(tmp_path, monkeypatch):
    out: list[tuple[str, dict]] = []
    monkeypatch.setattr(mtp, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(mtp, "_record_policy_event_safe", lambda video_id, **kw: out.append((video_id, kw)))
    return out


def _save(tmp_path, response_text: str, **kw):
    prompt = tmp_path / "policy_analysis_part_1.md"
    prompt.write_text("prompt", encoding="utf-8")
    return mtp.save_transcript_policy_output(
        tmp_path / "cache", VIDEO, model="claude-haiku-5-5", response_text=response_text, prompt_path=prompt,
        transcript_meta={"video_id": VIDEO.video_id}, enrich_legislation=False, record_db_events=True,
        state_code="AL", **kw,
    )  # fmt: skip


def test_part1_only_run_writes_no_report_event(stamps, tmp_path):
    _save(tmp_path, PART1_JSON)
    assert [s[1]["stage"] for s in stamps] == ["analysis"]


def test_part1_only_full_tier_writes_no_report_event(stamps, tmp_path):
    _save(tmp_path, PART1_JSON, analysis_tier="full")
    assert [s[1]["stage"] for s in stamps] == ["analysis"]
    assert stamps[0][1]["tier"] == "full"


def test_inline_report_markdown_is_stamped_on_its_own_tier(stamps, tmp_path, monkeypatch):
    monkeypatch.setattr(mtp, "_split_gemini_documents", lambda text: (json.loads(PART1_JSON), ["# Report\n\nBody"]))
    _save(tmp_path, PART1_JSON, analysis_tier="full")
    report = [kw for _, kw in stamps if kw["stage"] == "report"]
    assert len(report) == 1 and report[0]["ok"] is True and report[0]["tier"] == "full"


def test_part2_skip_on_invalid_part1_writes_no_report_error(stamps, tmp_path, monkeypatch):
    analysis = tmp_path / "analysis.json"
    analysis.write_text(json.dumps({"_error": "bad json"}), encoding="utf-8")
    monkeypatch.setattr(mtp, "prepare_part1_request", lambda *a, **k: SimpleNamespace(video=VIDEO, model="m", user_message="MSG", jurisdiction_id="j", state_code="AL", transcript_block="", transcript_meta={}))
    monkeypatch.setattr(mtp, "call_gemini_text", lambda **k: SimpleNamespace(text="x", usage=None))
    monkeypatch.setattr(mtp, "save_part1_response", lambda *a, **k: analysis)
    monkeypatch.setattr(mtp, "analysis_ready_for_part2", lambda a: False)
    monkeypatch.setenv("LLM_USAGE_LOG", "0")
    args = mtp.build_parser().parse_args(["--video-id", VIDEO.video_id, "--output-dir", str(tmp_path)])
    args.run_part_2 = True
    out = mtp.process_one_video(VIDEO, args, speaker_hints="", known=[], api_key="k")
    assert out == analysis
    assert [kw for _, kw in stamps if kw["stage"] == "report"] == []


class _Cur:
    def __init__(self, log):
        self.log, self.rowcount = log, 7

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params):
        self.log.append((sql, params))

    def fetchone(self):
        return (3,)


class _Conn:
    def __init__(self):
        self.log, self.committed = [], False

    def cursor(self):
        return _Cur(self.log)

    def commit(self):
        self.committed = True


def test_cleanup_dry_run_counts_only_the_two_noise_messages():
    from llm.gemini.clear_report_error_noise import (
        NOISE_MESSAGES,
        clear_report_error_noise,
    )

    conn = _Conn()
    assert clear_report_error_noise(conn, apply=False) == {"policy_report_error": 3, "policy_report_full_error": 3}
    assert not conn.committed and all(sql.startswith("SELECT COUNT") for sql, _ in conn.log)
    assert all(params == (list(NOISE_MESSAGES),) for _, params in conn.log)


def test_cleanup_apply_nulls_only_report_error_columns():
    from llm.gemini.clear_report_error_noise import clear_report_error_noise

    conn = _Conn()
    assert clear_report_error_noise(conn, apply=True) == {"policy_report_error": 7, "policy_report_full_error": 7}
    assert conn.committed
    assert [sql.split(" SET ")[1].split(" WHERE")[0] for sql, _ in conn.log] == [
        "policy_report_error = NULL", "policy_report_full_error = NULL"]  # fmt: skip
