"""The strong-language rule of the topic clips is the API's own (#5698): dbt can't import it, so a copy is kept and compared."""

from __future__ import annotations

import re
from pathlib import Path

from api.content_safety import UNSAFE_PG_PATTERN, UNSAFE_SPEECH_PG_PATTERN

MACROS = Path(__file__).resolve().parents[1] / "dbt_project" / "macros" / "reel_topic_rules.sql"
MODELS = Path(__file__).resolve().parents[1] / "dbt_project" / "models" / "intermediate"
BUSIEST_MINUTE = MODELS / "int_topic_busiest_minute.sql"
TOPIC_CLIP = MODELS / "int_reel_topic_clip.sql"


def test_the_topic_clips_use_the_same_unsafe_words_as_the_api():
    body = re.search(r"macro reel_unsafe_speech_pattern\(\) -%\}\n'(.*)'\n", MACROS.read_text(encoding="utf-8"))
    assert body and body.group(1) == UNSAFE_SPEECH_PG_PATTERN


def test_the_reel_partial_indexes_use_the_same_unsafe_listing_words_as_the_api():
    body = re.search(r"macro reel_unsafe_listing_pattern\(\) -%\}\n'(.*)'\n", MACROS.read_text(encoding="utf-8"))
    assert body and body.group(1) == UNSAFE_PG_PATTERN


def test_topic_minute_since_defaults_to_2025_01_01():
    sql = BUSIEST_MINUTE.read_text(encoding="utf-8")
    assert "var('topic_minute_since', '2025-01-01')" in sql


def test_open_publica_clips_deduplicate_against_youtube_and_require_video_files():
    busiest = BUSIEST_MINUTE.read_text(encoding="utf-8")
    clip = TOPIC_CLIP.read_text(encoding="utf-8")
    for sql in (busiest, clip):
        assert "meeting_openpublica" in sql
        assert "in_our_archive" in sql
        assert r"\.(mp4|m4v|webm|mov)(\?|$)" in sql
    assert "meeting_source_map" in clip
    assert "openpublica_youtube_mirror" in clip
    assert "o.player = 'youtube' and a.player <> 'youtube'" in clip


def test_jev_reel_minute_cutoff_stays_disabled_until_blind_check_and_requires_minute_text():
    macros = MACROS.read_text(encoding="utf-8")
    clip = TOPIC_CLIP.read_text(encoding="utf-8")
    assert "var('reel_minute_jev_cutoff', 1.01)" in macros
    assert "stg_jev__reel_minute" in clip
    assert "said.minute_text is not null" in clip
