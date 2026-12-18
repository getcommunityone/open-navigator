"""Discover writes an operator summary from a reject counter (#710)."""

from __future__ import annotations

from pathlib import Path

from loguru import logger
from scrapers.youtube.discover_action_log import (
    DiscoverIssueStats,
    classify_reject_reason,
    is_homepage_timeout,
    write_discover_action_required,
)


def test_classify_splits_operator_blocks_from_noise() -> None:
    assert classify_reject_reason("quotaExceeded") == ("quotaExceeded", True)
    assert classify_reject_reason("uploads_fetch_failed:quotaExceeded")[1] is True
    assert classify_reject_reason("uploads_fetch_failed:HTTP Error 403: Forbidden") == ("uploads_403", True)
    assert classify_reject_reason("missing_youtube_api_key") == ("missing_api_key", True)
    assert classify_reject_reason("vpn_wait_exhausted") == ("vpn_wait_exhausted", True)
    assert classify_reject_reason("homepage_timeout") == ("homepage_timeout", False)
    assert classify_reject_reason("channel_gate:refused") == ("channel_gate_or_jev", False)
    assert classify_reject_reason("jev_exhausted:below keep threshold") == ("channel_gate_or_jev", False)
    assert is_homepage_timeout(TimeoutError("timed out"))


def test_write_summary_from_reject_counter(tmp_path: Path) -> None:
    stats = DiscoverIssueStats()
    stats.note_state("GA")
    stats.record_reject("atlanta_1304000", "quotaExceeded", count=2)
    stats.record_reject("atlanta_1304000", "homepage_timeout", count=4)
    stats.record_reject("savannah_1369000", "channel_gate:refused", count=3)
    stats.record_reject(None, "missing_youtube_api_key")

    messages: list[str] = []
    sink = logger.add(lambda msg: messages.append(msg.record["message"]), level="WARNING")
    try:
        stable = write_discover_action_required(stats, out_dir=tmp_path, stamp="20261215_230000")
        again = write_discover_action_required(stats, out_dir=tmp_path, stamp="20261215_230000")
    finally:
        logger.remove(sink)

    assert stable == tmp_path / "ACTION_REQUIRED.md"
    assert again == stable
    stamped = tmp_path / "discover_action_required_20261215_230000.md"
    body = stable.read_text(encoding="utf-8")
    assert body == stamped.read_text(encoding="utf-8")
    action, _, noise = body.partition("## Other rejects")
    assert "## Action required" in action
    assert "quotaExceeded" in action
    assert "midnight Pacific" in action
    assert "missing_api_key" in action
    assert "YOUTUBE_API_KEY" in action
    assert "homepage_timeout" not in action
    assert "channel_gate_or_jev" not in action
    assert "homepage_timeout: 4" in noise
    assert "channel_gate_or_jev: 3" in noise
    assert "GA" in body
    # One summary line, even though the file is written twice.
    assert len(messages) == 1
    assert "ACTION_REQUIRED.md" in messages[0]


def test_first_operator_block_writes_immediately(tmp_path: Path) -> None:
    stats = DiscoverIssueStats()
    stats.enable_autosave(tmp_path, "runstamp")
    messages: list[str] = []
    sink = logger.add(lambda msg: messages.append(str(msg.record["level"].name)), level="WARNING")
    try:
        stats.record_reject("place_a", "homepage_timeout")
        assert not (tmp_path / "ACTION_REQUIRED.md").exists()
        stats.record_reject("place_b", "quotaExceeded")
        assert (tmp_path / "ACTION_REQUIRED.md").exists()
        assert (tmp_path / "discover_action_required_runstamp.md").exists()
        stats.record_reject("place_c", "vpn_wait_exhausted")
        stats.write(out_dir=tmp_path, stamp="runstamp")
    finally:
        logger.remove(sink)

    assert messages == ["ERROR"]
    body = (tmp_path / "ACTION_REQUIRED.md").read_text(encoding="utf-8")
    assert "vpn_wait_exhausted" in body
    assert "Turn the VPN on" in body
