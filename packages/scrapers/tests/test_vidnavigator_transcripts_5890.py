"""Paid transcripts of platform videos: capped, never paid for twice, never over the platform's own captions (#5890)."""

import json
from datetime import date

import httpx
import pytest
from scrapers.platforms import vidnavigator_transcripts as vt

MEETINGS = [vt.Meeting("civicclerk", f"town.example:{n}", f"https://media.example.org/{n}.mp4", date(2026, 12, n), "town")
            for n in (9, 8, 7, 6, 5)]


def answer(credits=1.0):
    return {"data": {"task_status": "completed", "result": {"transcript": [
        {"text": "second  line", "start": 4.0, "end": 6.5, "speaker": "B"},
        {"text": "first line", "start": 0.0, "end": 4.0, "speaker": "A"},
        {"text": " ", "start": 7.0, "end": 8.0, "speaker": "A"}]}}, "usage": {"total_credits": credits}}


class FakeApi:
    def __init__(self, each=1.0, states=None, refuse_start=False):
        self.left, self.each, self.started, self.most, self.going = 50.0, each, [], 0, set()
        self.states, self.refuse_start = states or {}, refuse_start

    def credits_left(self):
        return self.left

    def start(self, url):
        if self.refuse_start:
            raise ValueError("HTTP 400 unsupported_url")
        self.started.append(url)
        self.going.add(url)
        self.most = max(self.most, len(self.going))
        return url

    def read(self, task):
        self.going.discard(task)
        state = self.states.get(task, "completed")
        if state == "completed":
            self.left -= self.each
        return state, answer(self.each)


def go(api, out, cap=40.0, meetings=MEETINGS):
    loaded = []
    return vt.run(meetings, api, out, lambda m, a: loaded.append(m.meeting_uid), cap=cap, sleep=lambda _s: None), loaded


def test_every_meeting_is_transcribed_newest_first_and_few_at_a_time(tmp_path):
    api = FakeApi()
    summary, loaded = go(api, tmp_path)
    assert summary == {"done": 5, "failed": 0, "not_started": 0, "stopped": None, "credits_used": 5.0, "credits_left": 45.0}
    assert api.started == [m.video_url for m in MEETINGS] and api.most == vt.AT_ONCE
    assert loaded == [m.meeting_uid for m in MEETINGS]
    assert not list(tmp_path.glob("*.task"))


def test_a_meeting_already_answered_or_started_is_not_paid_for_again(tmp_path):
    (tmp_path / f"{MEETINGS[0].file_stem}.json").write_text(json.dumps(answer()))
    (tmp_path / f"{MEETINGS[1].file_stem}.task").write_text("https://earlier")
    api = FakeApi()
    summary, loaded = go(api, tmp_path)
    assert summary["done"] == 5 and set(loaded) == {m.meeting_uid for m in MEETINGS}
    assert api.started == [m.video_url for m in MEETINGS[2:]]


def test_the_run_stops_before_the_cap_is_passed(tmp_path):
    api = FakeApi(each=2.0)
    summary, _ = go(api, tmp_path, cap=5.0)
    assert summary["credits_used"] <= 5.0 and "cap" in summary["stopped"] and summary["not_started"] > 0


def test_a_failed_or_lost_job_is_counted_and_the_rest_go_on(tmp_path):
    summary, loaded = go(FakeApi(states={MEETINGS[1].video_url: "failed", MEETINGS[3].video_url: "gone"}), tmp_path)
    assert (summary["done"], summary["failed"], summary["stopped"]) == (3, 2, None)
    assert MEETINGS[1].meeting_uid not in loaded and not (tmp_path / f"{MEETINGS[1].file_stem}.json").exists()


def test_one_failure_after_another_stops_the_run(tmp_path):
    summary, _ = go(FakeApi(refuse_start=True), tmp_path)
    assert summary["failed"] == 3 and "in a row" in summary["stopped"]


def test_a_refused_key_or_no_credits_stops_and_the_key_is_never_in_the_message():
    api = vt.Api("secret-key", httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(402, json={"error": "insufficient_credits"}))))
    with pytest.raises(vt.Stopped, match="insufficient_credits") as caught:
        api.start("https://media.example.org/1.mp4")
    assert "secret-key" not in str(caught.value)


def test_a_job_asks_for_speakers_and_waits_when_too_many_are_in_progress():
    seen = []

    def reply(request):
        seen.append(json.loads(request.content))
        return httpx.Response(429, json={"error": "too_many_active_jobs"})

    assert vt.Api("k", httpx.Client(transport=httpx.MockTransport(reply))).start("https://media.example.org/1.mp4") is None
    assert seen == [{"video_url": "https://media.example.org/1.mp4", "include_speakers": True}]


def test_an_answer_becomes_cues_in_time_order_with_letters_for_speakers():
    platform, uid, _url, language, text, segments, count = vt.caption_row(MEETINGS[0], answer())
    assert (platform, uid, language, text, count) == ("civicclerk", "town.example:9", "en", "first line second line", 2)
    assert json.loads(segments)[1] == {"start": 4.0, "duration": 2.5, "text": "second line", "speaker": "B"}
    assert vt.caption_row(MEETINGS[0], {"data": {"result": {"transcript": []}}}) is None


def test_a_meeting_archive_org_has_words_for_is_left_out():
    assert vt.without_archive_copies(MEETINGS[:2], {("town", date(2026, 12, 9))}) == [MEETINGS[1]]


def test_the_platforms_own_captions_are_never_replaced():
    assert "WHERE c.caption_source = 'vidnavigator'" in vt.UPSERT_SQL
    assert "c.meeting_uid IS NULL" in vt.QUEUE_SQL
