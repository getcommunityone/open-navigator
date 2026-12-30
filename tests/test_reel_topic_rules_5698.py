"""The strong-language rule of the topic clips is the API's own (#5698): dbt can't import it, so a copy is kept and compared."""

from __future__ import annotations

import re
from pathlib import Path

from api.content_safety import UNSAFE_SPEECH_PG_PATTERN

MACROS = Path(__file__).resolve().parents[1] / "dbt_project" / "macros" / "reel_topic_rules.sql"
BUSIEST_MINUTE = (
    Path(__file__).resolve().parents[1] / "dbt_project" / "models" / "intermediate" / "int_topic_busiest_minute.sql"
)


def test_the_topic_clips_use_the_same_unsafe_words_as_the_api():
    body = re.search(r"macro reel_unsafe_speech_pattern\(\) -%\}\n'(.*)'\n", MACROS.read_text(encoding="utf-8"))
    assert body and body.group(1) == UNSAFE_SPEECH_PG_PATTERN


def test_topic_minute_since_defaults_to_2025_01_01():
    sql = BUSIEST_MINUTE.read_text(encoding="utf-8")
    assert "var('topic_minute_since', '2025-01-01')" in sql
