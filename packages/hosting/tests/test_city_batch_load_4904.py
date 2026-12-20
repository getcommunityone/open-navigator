"""Tests for small-batch city data load coordinator (#4904)."""

from __future__ import annotations

import json

from hosting import city_batch_load as cbl


def test_select_city_batch_rotates_and_respects_explicit():
    queue = ["a", "b", "c", "d", "e"]
    batch1, cur1 = cbl.select_city_batch(queue, batch_size=3, cursor=0)
    assert batch1 == ["a", "b", "c"]
    assert cur1 == 3

    batch2, cur2 = cbl.select_city_batch(queue, batch_size=3, cursor=cur1)
    assert batch2 == ["d", "e", "a"]
    assert cur2 == 1

    explicit, cur3 = cbl.select_city_batch(
        queue, batch_size=2, cursor=cur2, explicit_cities=["tuscaloosa-al", "atlanta-ga"]
    )
    assert explicit == ["tuscaloosa-al", "atlanta-ga"]
    assert cur3 == cur2


def test_run_batch_dry_run_writes_nothing(tmp_path):
    rec = cbl.run_batch(cache_root=tmp_path, batch_size=3, dry_run=True)
    assert rec.status == "dry-run"
    assert len(rec.cities) == 3
    assert not (tmp_path / "city_batch_load" / "runs.jsonl").exists()


def test_run_batch_ok_advances_cursor_logs_and_notifies(tmp_path, monkeypatch):
    shot = tmp_path / "ntfy_screenshots" / "city.png"
    shot.parent.mkdir(parents=True)
    shot.write_bytes(b"\x89PNGfake")
    sent: list[tuple] = []
    monkeypatch.setattr(
        cbl,
        "upload_screenshot_to_drive",
        lambda path, env=None: "https://drive.google.com/file/d/drive123/view",
    )
    monkeypatch.setattr(
        cbl.ntfy,
        "result",
        lambda title, body, screenshot=None, env=None: sent.append((title, body, screenshot)) or True,
    )
    monkeypatch.delenv("NTFY_TOKEN", raising=False)

    rec = cbl.run_batch(
        cache_root=tmp_path,
        batch_size=3,
        selector="nightly_meetings_topic_nightly",
        dbt_runner=lambda **kw: True,
        warm_runner=lambda url: True,
        screenshot_runner=lambda *a, **kw: shot,
    )
    assert rec.status == "ok"
    assert rec.dbt_ok is True
    assert rec.warm_ok is True
    assert rec.screenshot_path == str(shot)
    assert len(sent) == 1
    assert "You need to: nothing" in sent[0][1]
    assert "https://drive.google.com/file/d/drive123/view" in sent[0][1]
    assert sent[0][2] is None  # public topic: raw image never attached

    state = json.loads((tmp_path / "city_batch_load" / "state.json").read_text())
    assert state["cursor"] == 3
    lines = (tmp_path / "city_batch_load" / "runs.jsonl").read_text().splitlines()
    assert len(lines) == 1


def test_run_batch_dbt_failure_alerts_and_keeps_cursor(tmp_path, monkeypatch):
    alerts: list[tuple] = []
    monkeypatch.setattr(
        cbl.ntfy,
        "needs_you",
        lambda title, body, action_id="", screenshot=None, env=None: alerts.append((title, body, action_id)) or True,
    )

    rec = cbl.run_batch(
        cache_root=tmp_path,
        batch_size=2,
        models=("meeting_source_map",),
        dbt_runner=lambda **kw: False,
        warm_runner=lambda url: (_ for _ in ()).throw(AssertionError("warm should not run")),
        screenshot_runner=lambda *a, **kw: None,
    )
    assert rec.status == "failed"
    assert rec.dbt_ok is False
    assert rec.warm_ok is None
    assert len(alerts) == 1
    assert alerts[0][2] == ""
    assert not (tmp_path / "city_batch_load" / "state.json").exists()
