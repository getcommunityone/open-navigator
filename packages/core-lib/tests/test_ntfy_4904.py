"""Tests for Research Forge-style ntfy alerts, screenshots, and daily brief (#4904)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest import mock

import pytest
from core_lib.notify import daily_brief, ntfy, screenshot


def _fake_urlopen(captured: list[dict]):
    def _open(req, timeout=30):
        headers = {k.lower(): v for k, v in req.headers.items()}
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": headers,
                "data": req.data,
            }
        )
        resp = mock.MagicMock()
        resp.read.return_value = b"ok"
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    return _open


def test_plain_body_and_central_time():
    when = datetime(2026, 11, 20, 18, 46, tzinfo=UTC)
    assert ntfy.central_time(when) == "12:46 PM Central"
    body = ntfy.plain_body(
        "Five cities updated.",
        detail=f"Finished at {ntfy.central_time(when)}.",
        need="nothing",
        ref="4904",
    )
    lines = body.splitlines()
    assert lines[0] == "Five cities updated."
    assert lines[-2] == "You need to: nothing"
    assert lines[-1] == "[4904]"


def test_needs_you_with_token_sends_yes_no_buttons(monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(ntfy.urllib.request, "urlopen", _fake_urlopen(captured))
    env = {
        "NTFY_TOPIC": "topic-main",
        "NTFY_REPLY_TOPIC": "topic-reply",
        "NTFY_TOKEN": "tk_secret",
    }
    body = ntfy.plain_body("Next batch is ready.", need="say Yes to run, or No to skip")
    assert ntfy.needs_you("Run next city batch", body, "act-1", env=env) is True
    req = captured[0]
    assert req["method"] == "POST"
    assert req["url"].endswith("/topic-main")
    assert req["headers"]["priority"] == "high"
    assert "http, Yes," in req["headers"]["actions"]
    assert "http, No," in req["headers"]["actions"]
    assert "Bearer tk_secret" in req["headers"]["actions"]


def test_needs_you_public_topic_omits_yes_button(monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(ntfy.urllib.request, "urlopen", _fake_urlopen(captured))
    env = {
        "NTFY_TOPIC": "topic-main",
        "NTFY_REPLY_TOPIC": "topic-reply",
    }
    body = ntfy.plain_body("Next batch is ready.", need="say Yes to run, or No to skip")
    assert ntfy.needs_you("Run next city batch", body, "act-2", env=env) is True
    req = captured[0]
    assert "http, Yes," not in req["headers"]["actions"]
    assert "http, No," in req["headers"]["actions"]
    assert b"<your PIN>" in req["data"]


def test_needs_you_empty_action_id_is_urgent_no_buttons(monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(ntfy.urllib.request, "urlopen", _fake_urlopen(captured))
    env = {"JOB_WATCH_NTFY_TOPIC": "fallback-topic"}
    body = ntfy.plain_body("The watcher stopped.", need="restart the watcher")
    assert ntfy.needs_you("Watcher stopped", body, "", env=env) is True
    assert captured[0]["headers"]["priority"] == "urgent"
    assert "actions" not in captured[0]["headers"]
    assert captured[0]["url"].endswith("/fallback-topic")


def test_result_and_daily_priorities_and_validation(monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(ntfy.urllib.request, "urlopen", _fake_urlopen(captured))
    env = {"NTFY_TOPIC": "topic-main"}

    with pytest.raises(ValueError):
        ntfy.result("Bad", ntfy.plain_body("Oops", need="fix it"), env=env)
    with pytest.raises(ValueError):
        ntfy.needs_you("Bad", ntfy.plain_body("Nothing", need="nothing"), "", env=env)

    assert ntfy.result("Done", ntfy.plain_body("Updated.", need="nothing"), env=env) is True
    assert ntfy.daily("All quiet overnight.", env=env) is True
    assert captured[0]["headers"]["priority"] == "default"
    assert captured[1]["headers"]["priority"] == "low"
    assert b"You need to: nothing" in captured[1]["data"]


def test_missing_topic_returns_false():
    assert ntfy.result("Done", ntfy.plain_body("Updated.", need="nothing"), env={}) is False


def test_screenshot_put_attachment_and_missing_fallback(tmp_path, monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(ntfy.urllib.request, "urlopen", _fake_urlopen(captured))
    img = tmp_path / "shot.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    # Public topic (no NTFY_TOKEN): never attach raw image bytes to ntfy
    assert (
        ntfy.result(
            "City batch done",
            ntfy.plain_body("Updated 5 cities.", detail="Tuscaloosa, Atlanta.", need="nothing"),
            screenshot=img,
            env={"NTFY_TOPIC": "topic-main"},
        )
        is True
    )
    assert captured[0]["method"] == "POST"

    # Token-protected topic: attaches screenshot via PUT
    auth_env = {"NTFY_TOPIC": "topic-main", "NTFY_TOKEN": "tk_secret"}
    assert (
        ntfy.result(
            "City batch done",
            ntfy.plain_body("Updated 5 cities.", detail="Tuscaloosa, Atlanta.", need="nothing"),
            screenshot=img,
            env=auth_env,
        )
        is True
    )
    req = captured[1]
    assert req["method"] == "PUT"
    assert req["data"] == img.read_bytes()
    assert req["headers"]["x-filename"] == "shot.png"
    assert req["headers"]["content-type"] == "image/png"
    assert " | " in req["headers"]["x-message"]

    # Missing screenshot falls back cleanly to POST text
    assert (
        ntfy.result(
            "City batch done",
            ntfy.plain_body("Updated 5 cities.", need="nothing"),
            screenshot=tmp_path / "missing.png",
            env=auth_env,
        )
        is True
    )
    assert captured[2]["method"] == "POST"


def test_upload_screenshot_to_drive_private_url(tmp_path):
    img = tmp_path / "brief.png"
    img.write_bytes(b"\x89PNGfake")
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[1] == "copyto":
            return mock.Mock(returncode=0, stdout="")
        if cmd[1] == "lsjson":
            return mock.Mock(returncode=0, stdout=json.dumps({"ID": "abc123XYZ"}))
        raise AssertionError(f"unexpected rclone command: {cmd}")

    url = screenshot.upload_screenshot_to_drive(img, runner=fake_run, env={})
    assert url == "https://drive.google.com/file/d/abc123XYZ/view"
    assert calls[0] == [
        "rclone",
        "copyto",
        str(img),
        "gdrive:open-navigator-screenshots/ntfy/brief.png",
    ]
    assert calls[1] == [
        "rclone",
        "lsjson",
        "--stat",
        "gdrive:open-navigator-screenshots/ntfy/brief.png",
    ]
    assert all("link" not in c for c in calls)

    def fail_run(cmd, **kwargs):
        return mock.Mock(returncode=1, stdout="")

    assert screenshot.upload_screenshot_to_drive(img, runner=fail_run, env={}) is None


def test_screenshot_route_safety_and_prune(tmp_path):
    assert screenshot.is_safe_route("/") is True
    assert screenshot.is_safe_route("/town/tuscaloosa-al") is True
    assert screenshot.is_safe_route("/admin") is False
    assert screenshot.is_safe_route("/admin/batch-jobs") is False
    assert screenshot.is_safe_route("/api/admin/cache-version") is False

    assert screenshot.capture_frontend_screenshot("/admin/batch-jobs", out_dir=tmp_path) is None

    for i in range(5):
        p = tmp_path / f"shot_{i}.png"
        p.write_bytes(b"png")
    removed = screenshot.prune_old_screenshots(tmp_path, keep=2)
    assert removed == 3
    assert len(list(tmp_path.glob("*.png"))) == 2


def test_daily_brief_build_message(tmp_path):
    now = datetime(2026, 12, 20, 13, 5, tzinfo=UTC)
    runs_dir = tmp_path / "city_batch_load"
    runs_dir.mkdir(parents=True)
    run = {
        "started_at": (now - timedelta(hours=2)).isoformat(),
        "finished_at": (now - timedelta(hours=1, minutes=55)).isoformat(),
        "cities": ["tuscaloosa-al", "atlanta-ga"],
        "status": "ok",
    }
    (runs_dir / "runs.jsonl").write_text(json.dumps(run) + "\n", encoding="utf-8")

    msg = daily_brief.build_message(tmp_path, now=now)
    assert "1 small-batch city load updated the local site" in msg
    assert "tuscaloosa-al, atlanta-ga" in msg
    assert "You need to: nothing" in msg
    assert "Central." in msg


def _sample_pipeline(now: datetime) -> dict:
    return {
        "generated_at": now.isoformat(),
        "stages": {
            "discover": {
                "scope": "ALL",
                "stage": "discover",
                "done": 11058,
                "total": 91761,
                "discover_found_24h": 1471,
                "added_24h": None,
                "last_at": (now - timedelta(minutes=1)).isoformat(),
            },
            "videos": {
                "scope": "ALL",
                "stage": "videos",
                "done": 599399,
                "total": 599399,
                "added_24h": 16983,
                "last_at": (now - timedelta(minutes=5)).isoformat(),
            },
            "transcripts": {
                "scope": "ALL",
                "stage": "transcripts",
                "done": 375981,
                "total": 381266,
                "added_24h": 14,
                "last_at": (now - timedelta(hours=16)).isoformat(),
            },
            "transcripts_diarized": {
                "scope": "ALL",
                "stage": "transcripts_diarized",
                "done": 1974,
                "total": 375981,
                "added_24h": None,
                "last_at": (now - timedelta(hours=10)).isoformat(),
            },
            "analyses_light": {
                "scope": "ALL",
                "stage": "analyses_light",
                "done": 54001,
                "total": 375981,
                "added_24h": None,
                "last_at": (now - timedelta(days=4)).isoformat(),
            },
        },
    }


def test_daily_brief_build_message_with_pipeline_and_running_units(tmp_path):
    now = datetime(2026, 12, 26, 2, 0, tzinfo=UTC)
    topic_dir = tmp_path / "topic_nightly"
    topic_dir.mkdir(parents=True)
    (topic_dir / "runs.jsonl").write_text(
        json.dumps(
            {
                "started_at": (now - timedelta(hours=5)).isoformat(),
                "finished_at": (now - timedelta(hours=4)).isoformat(),
                "status": "failed",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    msg = daily_brief.build_message(
        tmp_path,
        now=now,
        pipeline=_sample_pipeline(now),
        active_units={"gemini-free-daily.service", "topic-nightly.service"},
    )
    assert "Pipeline 24h: Discover +1,471, Videos +17.0k, Transcripts +14." in msg
    assert "Pipeline: Discover 11.1k/91.8k (+1,471" in msg
    assert "Speakers 1,974/376k (running, 10h ago)" in msg
    assert "Analysis 54.0k/376k (4d ago)" in msg
    assert "Topic nightly (24h): running now (prev: failed)." in msg
    assert "City batches (24h): none ran yet." not in msg


def test_daily_brief_fetch_pipeline_snapshot_handles_unreachable():
    import urllib.error

    with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
        assert daily_brief.fetch_pipeline_snapshot("http://127.0.0.1:1") is None


def test_render_pipeline_card_creates_png(tmp_path):
    pil_image = pytest.importorskip("PIL.Image")
    now = datetime(2026, 12, 26, 2, 0, tzinfo=UTC)
    path = daily_brief.render_pipeline_card(
        _sample_pipeline(now),
        out_dir=tmp_path,
        topic_line="Topic nightly (24h): running now (prev: failed).",
        jobs_line="Jobs and disks: no stalled jobs or low disks.",
        now=now,
        active_units={"discover-watch.service", "gemini-free-daily.service"},
    )
    assert path is not None
    assert path.is_file()
    assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    with pil_image.open(path) as img:
        assert img.size == (760, 560)


def test_daily_brief_names_a_stage_that_did_far_too_little_5666(tmp_path):
    """Five caption runs ended with "success" after YouTube blocked them; the brief said "Transcripts +14"."""
    now = datetime(2026, 12, 29, 14, 0, tzinfo=UTC)
    msg = daily_brief.build_message(tmp_path, now=now, pipeline=_sample_pipeline(now))
    assert msg.splitlines()[0] == "Too low: 14 new transcripts in 24 hours, expected 500 or more."
    assert "Pipeline 24h: Discover +1,471" in msg
    assert "You need to: ask Claude why, and to fix it" in msg


@pytest.mark.parametrize(
    ("discover", "expected"),
    [
        ({"pace_search_24h": 241, "not_searched": 58071}, ["241 places searched in 24 hours, expected 1,500 or more"]),
        ({"pace_search_24h": 0, "not_searched": 0}, []),  # every place is searched
        ({"pace_search_24h": 2270, "not_searched": 58071}, []),
        ({"not_searched": 58071}, []),  # the API gave no number, so nothing is claimed
    ],
)
def test_too_low_needs_a_real_number_and_work_left_5666(discover, expected):
    assert daily_brief.too_low({"stages": {"discover": discover}}) == expected
    assert daily_brief.too_low(None) == []


def test_too_low_watches_the_nightly_job_not_another_source_5706():
    """Open Publica's labels and archive.org's thousands of transcripts must not hide that a nightly job stopped."""
    stages = {
        "transcripts_diarized": {
            "added_24h": 400,
            "sources": [{"key": "gemini", "added_24h": 3}, {"key": "openpublica_labels", "added_24h": 397}],
        },
        "transcripts": {
            "added_24h": 9100,
            "breakdown": [{"entity": "youtube", "done": 1}, {"entity": "internet_archive", "added_24h": 9000}],
        },
    }
    assert daily_brief.too_low({"stages": stages}) == [
        "100 new transcripts in 24 hours, expected 500 or more",
        "3 meetings with speakers labelled by Gemini in 24 hours, expected 50 or more",
    ]


def test_too_low_is_loud_once_a_day_and_never_at_night_5666(tmp_path):
    three_am, eight_am = datetime(2026, 12, 30, 9, tzinfo=UTC), datetime(2026, 12, 30, 14, tzinfo=UTC)
    assert not daily_brief.urgent_is_due(tmp_path, three_am)
    assert daily_brief.urgent_is_due(tmp_path, eight_am)
    daily_brief.note_urgent_sent(tmp_path, eight_am)
    assert not daily_brief.urgent_is_due(tmp_path, eight_am + timedelta(hours=1))
    assert daily_brief.urgent_is_due(tmp_path, eight_am + timedelta(days=1))
