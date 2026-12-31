"""One sign-in, a cost cap, sound-only streams and the transcript rows of a long Colab batch (#5890). No network, no GPU."""

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest
from llm.gemini.diarize_postprocess import make_diarization_pipeline
from llm.gpu import colab_diarize as cd
from llm.gpu import colab_launch as cl
from llm.gpu import diarize_common as dc
from llm.gpu import platform_transcripts as pt

URLS = [f"https://media.example.org/town/{n}.mp4" for n in ("a1", "b2", "c3", "d4")]
RESULT = {"language": "en", "segments": [
    {"start": 4.0, "end": 6.5, "text": " second  line ", "speaker": "SPEAKER_01"},
    {"start": 0.0, "end": 4.0, "text": "first line", "speaker": "SPEAKER_00"},
    {"start": 7.0, "end": 8.0, "text": "  ", "speaker": "SPEAKER_00"}]}


class FakeColab:
    """A session that finishes one meeting per poll and uses ``per_poll`` units each time."""

    def __init__(self, per_poll=1.0, fail_polls=0):
        self.balance, self.per_poll, self.fail_polls, self.names, self.codes = 100.0, per_poll, fail_polls, [], []

    def usage(self):
        return SimpleNamespace(paid_compute_units_balance=self.balance, consumption_rate_hourly=1.76)

    def run(self, code, timeout):
        self.codes.append(code)
        if "POLL" not in code:
            return "ready"
        if self.fail_polls:
            self.fail_polls -= 1
            raise ConnectionError("dropped")
        self.names.append(cl.result_name(URLS[len(self.names)]))
        self.balance -= self.per_poll
        return "POLL" + json.dumps({"names": [*self.names, "usage.jsonl"], "running": len(self.names) < 4, "tail": ""})

    def download(self, remote, local):
        local.write_text(json.dumps(RESULT))


def go(colab, tmp_path, monkeypatch, cap=18.0):
    monkeypatch.setenv("HF_TOKEN", "hf_not_a_real_one")
    return cl.supervise(colab, dict.fromkeys(URLS, 3600.0), tmp_path, ref="main", run_date="2026-12-31", cap=cap,
                        balance_before=100.0, sleep=lambda _s: None, clock=lambda: 0.0)


def test_a_batch_runs_to_the_end_and_brings_every_result_back(tmp_path, monkeypatch):
    assert go(FakeColab(), tmp_path, monkeypatch) == "finished"
    assert all((tmp_path / cl.result_name(u)).exists() for u in URLS)
    assert json.loads((tmp_path / "status.json").read_text())["units_used"] == 4.0


def test_after_two_meetings_a_run_that_would_pass_the_cap_stops(tmp_path, monkeypatch):
    colab = FakeColab(per_poll=5.0)
    assert "about 20.0 units" in go(colab, tmp_path, monkeypatch)
    assert len(colab.names) == 2


def test_a_dropped_connection_does_not_end_the_run_but_a_long_one_does(tmp_path, monkeypatch):
    assert go(FakeColab(fail_polls=3), tmp_path, monkeypatch) == "finished"
    (tmp_path / "x").mkdir()
    assert "half an hour" in go(FakeColab(fail_polls=99), tmp_path / "x", monkeypatch)


def test_results_already_here_are_not_paid_for_again(tmp_path, monkeypatch):
    for u in URLS:
        (tmp_path / cl.result_name(u)).write_text("{}")
    colab = FakeColab()
    assert go(colab, tmp_path, monkeypatch) == "nothing left to do"
    assert colab.codes == []


def test_a_stop_file_ends_the_run(tmp_path, monkeypatch):
    (tmp_path / "STOP").touch()
    assert go(FakeColab(), tmp_path, monkeypatch) == "stopped: STOP file"


def test_setting_up_is_counted_once_in_the_projection():
    assert cl.projected_cu(2.0, 3600, 36000, setup=1.0) == 11.0
    assert cl.projected_cu(2.0, 0, 36000) is None
    assert cl.reason_to_stop(18.0, 0, 0, 1, 18.0)


def test_the_launcher_and_the_gpu_step_name_a_result_alike():
    for url in [*URLS, "https://x.org/a%20b/c d.mp4?sig=1", "https://x.org/clip"]:
        assert cl.result_name(url) == dc.output_name(url)


def test_only_links_and_plain_branch_names_reach_the_session():
    with pytest.raises(ValueError):
        cl.read_items("rm -rf /\t5\n")
    with pytest.raises(ValueError):
        cl.setup_code("main; echo hi")
    for code in (cl.setup_code("feat/5890-x"), cl.start_code(URLS, "2026-12-31", 1.76), cl.poll_code("2026-12-31")):
        compile(code, "session", "exec")


def test_a_video_is_read_for_its_sound_only_and_a_short_stream_is_refused(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(dc.subprocess, "run", lambda cmd, **k: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    lengths = {"url": 3600.0, "file": 3590.0}
    monkeypatch.setattr(dc, "media_seconds", lambda s: lengths["url" if dc.is_url(str(s)) else "file"])
    assert dc.stream_audio(URLS[0], tmp_path / "a.wav") == tmp_path / "a.wav"
    assert "-vn" in calls[0] and calls[0][calls[0].index("-user_agent") + 1] == dc.USER_AGENT
    lengths["file"] = 1800.0
    with pytest.raises(ValueError, match="stopped early"):
        dc.stream_audio(URLS[0], tmp_path / "a.wav")


def test_the_next_sound_is_fetched_during_this_meeting_one_at_a_time(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_USAGE_LOG", "0")
    events = []

    def fetch(url, dest):
        events.append(("fetch", url))
        if url == URLS[1]:
            raise ValueError("the sound stopped early")
        return tmp_path / "a.wav"

    monkeypatch.setattr(cd, "fetch_media", fetch)
    rows = cd.run_batch(URLS[:3], cd.LocalStore(tmp_path / "out"), run_date="2026-12-31", limit=3, prefetch=True,
                        diarize_fn=lambda audio, **k: RESULT)
    assert [e[1] for e in events] == URLS[:3]
    assert [r["run_status_code"] for r in rows] == ["ok", "failed", "ok"]


def test_a_result_becomes_cues_in_time_order_with_speaker_labels(tmp_path):
    (tmp_path / dc.output_name(URLS[0])).write_text(json.dumps(RESULT))
    rows, missing = pt.read_rows("".join(f"{u}\t3600\tcivicclerk\tuid-{n}\n" for n, u in enumerate(URLS[:2])), tmp_path)
    assert missing == 1
    platform, uid, url, lang, raw, segments, count = rows[0]
    assert (platform, uid, url, lang, raw, count) == ("civicclerk", "uid-0", URLS[0], "en", "first line second line", 2)
    assert json.loads(segments)[1] == {"start": 4.0, "duration": 2.5, "text": "second line", "speaker": "SPEAKER_01"}
    assert pt.caption_row("p", "u", "x", {"segments": []}) is None


def test_a_machine_transcript_never_replaces_the_platforms_own():
    assert "WHERE c.caption_source = 'whisperx'" in pt.UPSERT


def test_a_run_whose_first_meeting_has_no_speakers_stops(tmp_path, monkeypatch):
    colab = FakeColab()
    silent = {"diarization_error": "GatedRepoError", "segments": [{"start": 0, "end": 1, "text": "x", "speaker": None}]}
    colab.download = lambda remote, local: local.write_text(json.dumps(silent))
    assert "no speakers" in go(colab, tmp_path, monkeypatch)
    assert len(colab.names) == 1


def test_the_speaker_step_is_found_when_whisperx_has_not_loaded_it(monkeypatch):
    module = SimpleNamespace(DiarizationPipeline=lambda token, device: (token, device))
    monkeypatch.setitem(sys.modules, "whisperx", SimpleNamespace(__path__=[]))
    monkeypatch.setitem(sys.modules, "whisperx.diarize", module)
    assert make_diarization_pipeline(SimpleNamespace(), "t", "cuda") == ("t", "cuda")
