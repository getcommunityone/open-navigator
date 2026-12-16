"""Browser Gemini drip reads the warehouse transcript, not the YouTube link (#626). No browser, no database."""

from __future__ import annotations

from llm.gemini import browser_policy_analysis as bpa

PROMPT = "Step 1 instructions.\n\n<transcript>\n{{TRANSCRIPT}}\n</transcript>\n\nReturn JSON."


def _video(video_id: str = "qV9I8WcZXfc") -> bpa.VideoRow:
    return bpa.VideoRow(
        video_id=video_id,
        video_url=f"https://www.youtube.com/watch?v={video_id}",
        title="Finance Committee",
        last_updated=None,
        event_date="2026-11-17",
        audio_file_path=None,
        jurisdiction_id="tuscaloosa_0177256",
    )


def _yt(segments=None, raw_text: str = "", auto: bool = True) -> dict:
    return {
        "video_id": "qV9I8WcZXfc",
        "language": "en",
        "is_auto_generated": auto,
        "raw_text": raw_text,
        "segments": segments or [],
        "transcript_source": "db_segments",
    }


def test_timed_segments_become_timestamped_lines() -> None:
    block = bpa.browser_transcript_block(
        _yt([{"text": "Call to order.", "start": 0, "duration": 2}, {"text": "Item 4, the budget.", "start": 3725.4}])
    )
    assert block is not None
    assert "[00:00:00] Call to order." in block
    assert "[01:02:05] Item 4, the budget." in block
    assert "bronze.bronze_event_youtube_transcript" in block
    assert "2 timed segments" in block


def test_untimed_row_uses_raw_text() -> None:
    block = bpa.browser_transcript_block(_yt(raw_text="Mayor: we approve the minutes."))
    assert block is not None and "Mayor: we approve the minutes." in block
    assert "untimed text" in block


def test_no_usable_transcript_is_none() -> None:
    assert bpa.browser_transcript_block(None) is None
    assert bpa.browser_transcript_block(_yt([{"text": "  ", "start": 1}])) is None


def test_long_transcript_is_cut_at_a_line_with_a_note() -> None:
    segs = [{"text": f"line {n} " + "x" * 50, "start": n} for n in range(100)]
    block = bpa.browser_transcript_block(_yt(segs), max_chars=500)
    assert block is not None
    body = block.split("=== TRANSCRIPT ===\n", 1)[1]
    assert "Transcript cut at 500 characters" in body
    kept = body.split("\n\n(Transcript cut")[0]
    assert len(kept) <= 500 and kept.endswith("x")


def test_transcript_fills_the_prompt_slot_once() -> None:
    out = bpa.part1_prompt_with_transcript(PROMPT, "=== TRANSCRIPT ===\n[00:00:01] Hello")
    assert "{{TRANSCRIPT}}" not in out
    assert out.count("<transcript>") == 1
    assert "[00:00:01] Hello" in out
    assert out.endswith("Return JSON.")
    # A prompt without a slot gets one appended.
    assert bpa.part1_prompt_with_transcript("No slot.", "T").endswith("<transcript>\nT\n</transcript>")


def test_media_context_treats_the_url_as_metadata_when_a_transcript_is_in_the_prompt() -> None:
    msg = bpa.build_user_message("POLICY", _video(), transcript_in_prompt=True)
    assert "transcript_text" in msg
    assert "do not try to watch it" in msg
    assert "Use the YouTube watch URL as the primary source" not in msg
    assert "https://www.youtube.com/watch?v=qV9I8WcZXfc" in msg  # still listed for media_sources[]
    old = bpa.build_user_message("POLICY", _video())
    assert "Use the YouTube watch URL as the primary source" in old


def test_video_without_transcript_is_skipped_and_with_one_is_injected() -> None:
    blocks = {"has": "=== TRANSCRIPT ===\n[00:00:05] Motion carries."}
    p1 = bpa._prepare_part1_prompt(PROMPT)
    skipped = bpa._prompts_for_video(
        _video("none"), part1_prompt=p1, policy_prompt="", two_part=True, transcript_loader=blocks.get
    )
    assert skipped[0] is None
    part1, _policy, in_prompt = bpa._prompts_for_video(
        _video("has"), part1_prompt=p1, policy_prompt="", two_part=True, transcript_loader=blocks.get
    )
    assert in_prompt is True and part1 is not None
    assert "Motion carries." in part1 and "inserted here" not in part1


def test_single_prompt_mode_injects_into_the_policy_prompt() -> None:
    _p1, policy, in_prompt = bpa._prompts_for_video(
        _video(), part1_prompt="", policy_prompt=PROMPT, two_part=False, transcript_loader=lambda _v: "T1"
    )
    assert in_prompt and "<transcript>\nT1\n</transcript>" in policy


def test_without_a_loader_the_prompt_points_at_youtube() -> None:
    part1, _policy, in_prompt = bpa._prompts_for_video(
        _video(), part1_prompt=PROMPT, policy_prompt="", two_part=True, transcript_loader=None
    )
    assert in_prompt is False
    assert part1 is not None and "Use the YouTube recording in MEDIA CONTEXT" in part1


def test_newest_implies_only_has_transcript(monkeypatch, tmp_path) -> None:
    seen: dict = {}

    def fake_fetch(db_url, jid, **kw):
        seen.update(kw)
        return []

    monkeypatch.setattr(bpa, "fetch_videos", fake_fetch)
    monkeypatch.setattr(bpa, "_database_url", lambda _x: "postgresql://unused")
    rc = bpa.main(["--jurisdiction-id", "tuscaloosa_0177256", "--newest", "3", "--dry-run"])
    assert rc == 1  # no videos from the fake
    assert seen["only_has_transcript"] is True
    assert seen["limit"] == 3
    assert seen["order_by"] == "published_at"
