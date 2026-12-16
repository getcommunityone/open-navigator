"""Offline tests for Pass 1 through the Gemini Batch API (#3098): fakes only, no network, no paid call."""

import argparse
import json
from types import SimpleNamespace

import pytest
from llm.gemini import audio_batch as ab
from llm.gemini import audio_extract as ae
from llm.gemini import batch_backlog as bb

MEETINGS = [
    {"video_id": "vidA", "place": "Athens", "state": "AL", "date": "2026-04-27", "minutes": 60},
    {"video_id": "vidB", "place": "Athens", "state": "AL", "date": "2026-05-04", "minutes": 30},
]


class FakeClient:
    def __init__(self, state="JOB_STATE_SUCCEEDED", results=b""):
        self.state, self.results, self.created = state, results, []
        self.batches = SimpleNamespace(get=self._get)
        self.files = SimpleNamespace(download=lambda file: self.results)

    def _get(self, name):
        return SimpleNamespace(name=name, state=SimpleNamespace(name=self.state), dest=SimpleNamespace(file_name="files/out"))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / "videos" / vid).mkdir(parents=True, exist_ok=True) or tmp_path / "videos" / vid)
    monkeypatch.setattr(ab, "jobs_dir", lambda: tmp_path)
    client = FakeClient()

    def create_job(c, requests_file, *, model, display_name):
        client.created.append((model, display_name, requests_file.read_text().splitlines()))
        return SimpleNamespace(name="batches/fake-1")

    monkeypatch.setattr(bb, "create_job", create_job)
    monkeypatch.setattr(ab, "_client", lambda key: client)
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: None)
    return client


def _submit(tmp_path, cap, dry=False, meetings=MEETINGS):
    f = tmp_path / "meetings.json"
    f.write_text(json.dumps(meetings))
    ns = argparse.Namespace(meetings=str(f), cap_usd=cap, key="GEMINI_API_KEY_1", slice_minutes=30, dry_run=dry)
    return ab.run_submit(ns)


def _result_line(key, text="00:05 | S1 | official | - | Hello.", video=28.3, out=9000, secs=1800):
    n = int(secs * video)
    return json.dumps({
        "key": key,
        "response": {
            "candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}],
            "usageMetadata": {
                "promptTokenCount": n + 228, "candidatesTokenCount": out,
                "promptTokensDetails": [{"modality": "VIDEO", "tokenCount": n}, {"modality": "TEXT", "tokenCount": 228}],
            },
        },
    })


def test_request_has_the_same_prompt_and_slice_as_transcribe():
    m = MEETINGS[0]
    line = ab.build_request(m, 1800, 3600, 32768)
    parts = line["request"]["contents"][0]["parts"]
    assert line["key"] == "vidA:1800"
    assert parts[0]["file_data"]["file_uri"] == "https://www.youtube.com/watch?v=vidA"
    assert parts[0]["video_metadata"] == {"fps": 0.05, "start_offset": "1800s", "end_offset": "3600s"}
    assert parts[1]["text"] == ae.transcribe_prompt("Athens", "AL", "2026-04-27", None, 1800)
    assert line["request"]["generation_config"] == {"max_output_tokens": 32768}


def test_submit_refuses_without_a_sourced_batch_price(env, tmp_path, monkeypatch):
    from llm.usage import prices

    full = prices.load_prices()
    stripped = {**full, "models": {**full["models"], ae.MODEL: {k: v for k, v in full["models"][ae.MODEL].items() if k != "batch"}}}
    monkeypatch.setattr(prices, "load_prices", lambda *a, **k: stripped)
    with pytest.raises(RuntimeError, match="no sourced batch price"):
        _submit(tmp_path, 5.0)
    assert env.created == []


def test_batch_rates_are_half_the_interactive_ones():
    i, b = ae.gemini_rates("interactive"), ae.gemini_rates("batch")
    assert all(b[k] == pytest.approx(i[k] / 2) for k in i)


def test_dry_run_writes_the_file_and_creates_no_job(env, tmp_path, capsys):
    assert _submit(tmp_path, 5.0, dry=True) == 0
    assert env.created == []
    out = json.loads(capsys.readouterr().out)
    assert out["slices"] == 3 and out["dry_run"] is True
    assert not list(tmp_path.rglob("*-pending.json"))


def test_submit_reserves_each_slice_at_the_batch_worst_case_before_the_job(env, tmp_path):
    assert _submit(tmp_path, 5.0) == 0
    (model, _, lines), = env.created
    assert model == ae.MODEL and len(lines) == 3
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")
    assert ae.spent_on_disk(["vidA", "vidB"]) == pytest.approx(3 * worst, abs=1e-4)
    assert worst < ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    assert len(list(tmp_path.rglob("*-batch-pending.json"))) == 3


def test_cap_never_exceeded_a_meeting_is_sent_whole_or_left_out(env, tmp_path, capsys):
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")
    assert _submit(tmp_path, 2.5 * worst) == 0  # room for vidA's 2 slices, not vidB's third
    (_, _, lines), = env.created
    assert [json.loads(x)["key"] for x in lines] == ["vidA:0", "vidA:1800"]
    assert ae.spent_on_disk(["vidA", "vidB"]) <= 2.5 * worst
    assert _submit(tmp_path, 0.5 * worst) == 2  # nothing fits: nothing sent
    assert len(env.created) == 1


def test_saved_slices_are_reused_not_sent_again(env, tmp_path):
    d = ae._cache_dir("vidB")
    raw = {"id": "old", "status": "completed", "usage": {}, "steps": [{"type": "model_output", "content": [{"text": "00:01 | S1 | official | - | Hi."}]}]}
    (d / "transcribe-X-00000-raw.json").write_text(json.dumps(raw))
    assert _submit(tmp_path, 5.0) == 0
    (_, _, lines), = env.created
    assert [json.loads(x)["key"] for x in lines] == ["vidA:0", "vidA:1800"]


def test_collect_saves_slices_settles_reservations_and_prices_at_the_batch_rate(env, tmp_path):
    _submit(tmp_path, 5.0)
    job = next(p for p in tmp_path.glob("*.json") if p.name != "meetings.json").stem
    env.results = "\n".join(_result_line(k) for k in ("vidA:0", "vidA:1800", "vidB:0")).encode()
    assert ab.run_collect(argparse.Namespace(job=job)) == 0
    assert not list(tmp_path.rglob("*-batch-pending.json"))  # every reservation settled
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert set(manifest["results"].values()) == {"saved"}
    assert set(manifest["stitched"]) == {"vidA", "vidB"}
    usage = ab.normalize_usage(json.loads(_result_line("k"))["response"])
    batch_cost = ae.gemini_usage_cost(usage, "batch")
    assert batch_cost == pytest.approx(ae.gemini_usage_cost(usage, "interactive") / 2)
    assert ae.spent_on_disk(["vidA", "vidB"]) == pytest.approx(3 * batch_cost, abs=1e-4)
    assert ae.saved_slice(ae._cache_dir("vidA"), 1800) is not None
    # collecting twice neither pays nor counts twice
    assert ab.run_collect(argparse.Namespace(job=job)) == 0
    assert ae.spent_on_disk(["vidA", "vidB"]) == pytest.approx(3 * batch_cost, abs=1e-4)


def test_a_failed_slice_is_settled_and_leaves_the_meeting_unstitched(env, tmp_path):
    _submit(tmp_path, 5.0)
    job = next(p for p in tmp_path.glob("*.json") if p.name != "meetings.json").stem
    bad = json.dumps({"key": "vidA:1800", "error": {"message": "video not accepted"}})
    env.results = "\n".join([_result_line("vidA:0"), bad, _result_line("vidB:0")]).encode()
    assert ab.run_collect(argparse.Namespace(job=job)) == 0
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert manifest["results"]["vidA:1800"].startswith("failed: video not accepted")
    assert set(manifest["stitched"]) == {"vidB"}
    assert not list(tmp_path.rglob("*-batch-pending.json"))


def test_collect_waits_for_a_running_job_and_keeps_reservations_when_it_ends_without_results(env, tmp_path):
    _submit(tmp_path, 5.0)
    job = next(p for p in tmp_path.glob("*.json") if p.name != "meetings.json").stem
    env.state = "JOB_STATE_RUNNING"
    assert ab.run_collect(argparse.Namespace(job=job)) == 4
    env.state = "JOB_STATE_EXPIRED"
    before = ae.spent_on_disk(["vidA", "vidB"])
    assert ab.run_collect(argparse.Namespace(job=job)) == 3
    assert ae.spent_on_disk(["vidA", "vidB"]) == before > 0
    assert len(list(tmp_path.rglob("*-batch-pending.json"))) == 3


def test_a_refused_create_releases_the_reservations_but_a_dropped_one_keeps_them(env, tmp_path, monkeypatch):
    class Refused(Exception):
        code = 400

    def refuse(*a, **k):
        raise Refused("bad request")

    monkeypatch.setattr(bb, "create_job", refuse)
    with pytest.raises(Refused):
        _submit(tmp_path, 5.0)
    assert not list(tmp_path.rglob("*-batch-pending.json"))

    def drop(*a, **k):
        raise ConnectionError("dropped")

    monkeypatch.setattr(bb, "create_job", drop)
    with pytest.raises(ConnectionError):
        _submit(tmp_path, 5.0)
    assert len(list(tmp_path.rglob("*-batch-pending.json"))) == 3


def test_a_duplicate_video_id_is_sent_and_reserved_once(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1], MEETINGS[1]]) == 0
    (_, _, lines), = env.created
    assert [json.loads(x)["key"] for x in lines] == ["vidB:0"]
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(worst, abs=1e-4)
    slices, _, _ = ab.plan_requests([MEETINGS[1], MEETINGS[1]], 5.0, 1800)
    assert slices == []  # the slice is held by the outstanding job, and the duplicate entry adds nothing


def test_a_slice_over_its_worst_case_fails_collect_and_blocks_submit(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = _result_line("vidB:0", video=400, out=9000).encode()  # far over the 29 tokens a second reserved
    assert ab.run_collect(argparse.Namespace(job=next(tmp_path.glob("2*.json")).stem)) == 5
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["results"]["vidB:0"] == "saved_over_worst_case"
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 5
    assert len(env.created) == 1  # no second job
    # a small raise below the observed rate (400 a second) does not lift the block; reaching it does
    old = ae.VIDEO_TOKENS_PER_SECOND
    try:
        ae.VIDEO_TOKENS_PER_SECOND = old + 1
        assert ab.over_worst_case_jobs() != []
        ae.VIDEO_TOKENS_PER_SECOND = 401
        assert ab.over_worst_case_jobs() == []
    finally:
        ae.VIDEO_TOKENS_PER_SECOND = old


def test_input_rate_over_reserved_is_flagged_even_with_small_output(env, tmp_path):
    # 45 tokens a second with ordinary output: total cost is under the worst case, input is not
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = _result_line("vidB:0", video=45, out=8500).encode()
    assert ab.run_collect(argparse.Namespace(job=next(tmp_path.glob("2*.json")).stem)) == 5
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["results"]["vidB:0"] == "saved_over_worst_case"
    assert ab.over_worst_case_jobs() != []
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 5


def test_a_reply_with_no_usage_stays_counted_at_its_worst_case(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {"candidates": [{"content": {"parts": [{"text": "00:05 | S1 | official | - | Hi."}]}}]},
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=next(tmp_path.glob("2*.json")).stem)) == 6
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["results"]["vidB:0"] == "saved_no_usage"
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(worst, abs=1e-4)


def _job(tmp_path):
    return next(tmp_path.glob("2*.json")).stem


def _worst():
    return ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")


def test_an_empty_response_with_no_usage_keeps_its_reservation(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]},
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 6
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["results"]["vidB:0"].startswith("failed_no_usage")
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)


def test_a_request_error_row_is_settled_and_a_bare_line_is_not(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({"key": "vidB:0", "error": {"message": "bad request"}}).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 0
    assert ae.spent_on_disk(["vidB"]) == 0.0


def test_a_result_line_with_no_response_and_no_error_keeps_its_reservation(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({"key": "vidB:0"}).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 6
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)


def test_an_empty_response_with_usage_is_priced_and_settled(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {
            "candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}],
            "usageMetadata": {"promptTokenCount": 51000, "candidatesTokenCount": 0, "thoughtsTokenCount": 30000},
        },
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 0
    spent = ae.spent_on_disk(["vidB"])
    assert 0 < spent < _worst()


def test_text_with_no_output_count_keeps_the_reservation(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {
            "candidates": [{"content": {"parts": [{"text": "00:05 | S1 | official | - | Hi."}]}}],
            "usageMetadata": {"promptTokenCount": 51000},
        },
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 6
    assert ae.spent_on_disk(["vidB"]) >= _worst() - 1e-4


def test_a_repeated_result_line_counts_its_usage_and_settles_nothing_twice(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = (_result_line("vidB:0") + "\n" + _result_line("vidB:0", text="again")).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 0
    one = ae.gemini_usage_cost(ab.normalize_usage(json.loads(_result_line("vidB:0"))["response"]), "batch")
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(2 * one, abs=1e-3)
    raw = [json.loads(f.read_text()) for f in (tmp_path / "videos" / "vidB").glob("*-raw.json")]
    assert len(raw) == 1 and "again" not in json.dumps(raw)


def test_submit_stays_blocked_until_the_constant_reaches_the_observed_rate(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = _result_line("vidB:0", video=45, out=8500).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 5
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["observed_rate"] == pytest.approx(45, abs=0.5)
    old = ae.VIDEO_TOKENS_PER_SECOND
    try:
        ae.VIDEO_TOKENS_PER_SECOND = 30
        assert ab.over_worst_case_jobs() != []
        assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 5
        ae.VIDEO_TOKENS_PER_SECOND = 46
        assert ab.over_worst_case_jobs() == []
    finally:
        ae.VIDEO_TOKENS_PER_SECOND = old


def test_a_slice_in_an_outstanding_job_is_not_sent_again(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 2  # nothing left to send
    assert len(env.created) == 1
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)


def test_input_over_reserved_with_no_output_count_still_blocks_submit(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {
            "candidates": [{"content": {"parts": [{"text": "00:05 | S1 | official | - | Hi."}]}}],
            "usageMetadata": {"promptTokenCount": 1800 * 168 + 228},  # the whole video billed, no output count
        },
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 5
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["results"]["vidB:0"] == "saved_over_worst_case"
    assert ab.over_worst_case_jobs() != []
    assert ae.spent_on_disk(["vidB"]) >= _worst() - 1e-4  # the reservation is kept, not settled


# --- #3146: output overrun, release, provisional manifest ---------------------------------------------------------


def _overrun_line(key, out=32768, thoughts=20000, video=28.3, secs=1800):
    n = int(secs * video)
    return json.dumps({
        "key": key,
        "response": {
            "candidates": [{"content": {"parts": [{"text": "00:05 | S1 | official | - | Hello."}]}, "finishReason": "MAX_TOKENS"}],
            "usageMetadata": {"promptTokenCount": n + 228, "candidatesTokenCount": out, "thoughtsTokenCount": thoughts},
        },
    })


def _release(job, key=None, dry=False):
    return ab.run_release(argparse.Namespace(job=job, key=key, dry_run=dry))


def test_an_output_overrun_blocks_submit_until_released_not_by_a_rate_raise(env, tmp_path, caplog):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    job = _job(tmp_path)
    env.results = _overrun_line("vidB:0").encode()  # input within its reservation, output + thinking past the cap
    assert ab.run_collect(argparse.Namespace(job=job)) == 5
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert manifest["results"]["vidB:0"] == ab.OUTPUT_OVERRUN
    assert ab.output_overrun_jobs() == {job: ["vidB:0"]}
    old = ae.VIDEO_TOKENS_PER_SECOND
    try:
        ae.VIDEO_TOKENS_PER_SECOND = manifest["video_tokens_per_second"] + 1  # the old way out: must not clear it
        assert ab.over_worst_case_jobs() == []
        assert ab.output_overrun_jobs() == {job: ["vidB:0"]}
        assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 5
    finally:
        ae.VIDEO_TOKENS_PER_SECOND = old
    assert len(env.created) == 1
    assert _release(job, "vidB:0", dry=True) == 0
    assert ab.output_overrun_jobs() == {job: ["vidB:0"]}  # a dry run changes nothing
    assert _release(job, "vidB:0") == 0
    assert ab.output_overrun_jobs() == {}
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert manifest["results"]["vidB:0"] == "released_output_overrun"
    assert [r["key"] for r in manifest["release_log"]] == ["vidB:0"]
    assert manifest["release_log"][0]["reason"] == ab.OUTPUT_OVERRUN
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 0


def test_an_empty_reply_billed_past_the_output_cap_is_an_overrun_too(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    env.results = json.dumps({
        "key": "vidB:0",
        "response": {
            "candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}],
            "usageMetadata": {"promptTokenCount": 51000, "candidatesTokenCount": 30000, "thoughtsTokenCount": 20000},
        },
    }).encode()
    assert ab.run_collect(argparse.Namespace(job=_job(tmp_path))) == 5
    assert ab.output_overrun_jobs() != {}


def test_release_settles_kept_reservations_after_a_dry_run_listing(env, tmp_path, capsys):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    job = _job(tmp_path)
    env.results = json.dumps({"key": "vidB:0"}).encode()  # no response, no error: the reservation is kept
    assert ab.run_collect(argparse.Namespace(job=job)) == 6
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)
    capsys.readouterr()
    assert _release(job, dry=True) == 0
    listing = json.loads(capsys.readouterr().out)
    assert [r["key"] for r in listing["slices"]] == ["vidB:0"] and listing["dry_run"] is True
    assert listing["slices"][0]["reason"].startswith("failed_no_usage")
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)  # unchanged
    assert _release(job) == 0
    assert ae.spent_on_disk(["vidB"]) == 0.0
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert [r["key"] for r in manifest["release_log"]] == ["vidB:0"]
    assert manifest["release_log"][0]["released_at"]
    capsys.readouterr()
    assert _release(job) == 0  # a second run finds nothing left
    assert json.loads(capsys.readouterr().out)["slices"] == []


def test_release_refuses_a_running_job_and_unknown_names(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    job = _job(tmp_path)
    assert _release("no-such-job") == 2
    assert _release(job, "vidB:9999") == 2
    assert _release(job) == 3  # not collected: its requests may still be billed
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)


def test_release_settles_a_job_that_ended_without_results(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    job = _job(tmp_path)
    env.state = "JOB_STATE_EXPIRED"
    assert ab.run_collect(argparse.Namespace(job=job)) == 3
    assert _release(job) == 0
    assert ae.spent_on_disk(["vidB"]) == 0.0


def test_a_crash_between_create_job_and_the_manifest_leaves_a_provisional_one(env, tmp_path, monkeypatch):
    def crash(c, requests_file, *, model, display_name):
        # the manifest already names every reservation before the job is created
        manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
        assert manifest["job_name"] is None and manifest["provisional"] is True
        assert list(manifest["slices"]) == ["vidB:0"]
        raise ConnectionError("process died")  # may have created the job: nothing is released

    monkeypatch.setattr(bb, "create_job", crash)
    with pytest.raises(ConnectionError):
        _submit(tmp_path, 5.0, meetings=[MEETINGS[1]])
    job = _job(tmp_path)
    manifest = json.loads((tmp_path / f"{job}.json").read_text())
    assert manifest["job_name"] is None
    assert ae.spent_on_disk(["vidB"]) == pytest.approx(_worst(), abs=1e-4)
    assert ab.run_collect(argparse.Namespace(job=job)) == 3  # no name to collect
    assert _release(job) == 0  # after the operator checked the console
    assert ae.spent_on_disk(["vidB"]) == 0.0
    assert json.loads((tmp_path / f"{job}.json").read_text())["release_log"][0]["reason"] == "job name lost at submit"


def test_a_created_job_fills_in_its_name_and_drops_provisional(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    manifest = json.loads(next(tmp_path.glob("2*.json")).read_text())
    assert manifest["job_name"] == "batches/fake-1" and "provisional" not in manifest


def test_release_is_a_cli_command():
    with pytest.raises(SystemExit) as e:
        ae.main(["release", "--help"])
    assert e.value.code == 0


def test_releasing_an_overrun_keeps_the_rate_block_when_input_was_over_too(env, tmp_path):
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[1]]) == 0
    job = _job(tmp_path)
    env.results = _overrun_line("vidB:0", video=45).encode()  # over its input reservation and its output cap
    assert ab.run_collect(argparse.Namespace(job=job)) == 5
    assert ab.over_worst_case_jobs() == [job]
    assert _release(job, "vidB:0") == 0
    assert ab.output_overrun_jobs() == {}
    assert ab.over_worst_case_jobs() == [job]  # the overrun is cleared, the too-low token rate is not
    assert _submit(tmp_path, 5.0, meetings=[MEETINGS[0]]) == 5
