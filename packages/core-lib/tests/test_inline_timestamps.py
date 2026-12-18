"""LocalView's "[H:MM:SS]" caption stamps come out of transcript text (#4305)."""

import re
from pathlib import Path

import pytest
from core_lib import text as t

STAMPED = "[0:04:18] approves a dental\n[0:04:20] provider service agreement between the\n[1:00:02] board"
MACRO = Path(__file__).resolve().parents[3] / "dbt_project/macros/strip_inline_timestamps.sql"


def test_a_phrase_split_by_a_stamp_is_whole_again():
    assert t.strip_inline_timestamps(STAMPED) == "approves a dental provider service agreement between the board"


@pytest.mark.parametrize(
    "plain",
    [
        "We start at 7:30 p.m. and end at 9:15.",
        "[7:30 p.m.] Call to order",
        "[Music] good evening",
        "word " * 100 + "[12:30] is in the notes",  # a bracketed time deep in an ordinary text
        "",
    ],
)
def test_ordinary_text_is_left_alone(plain):
    assert t.strip_inline_timestamps(plain) == plain
    assert t.inline_timestamp_segments(plain) == []


def test_none_is_empty():
    assert t.strip_inline_timestamps(None) == ""


def test_stamps_become_timed_segments():
    assert t.inline_timestamp_segments("[Music] [00:05] hello\n[1:02:03] there [1:02:09]") == [
        {"text": "[Music]", "start": 0.0},
        {"text": "hello", "start": 5.0},
        {"text": "there", "start": 3723.0},
    ]


def test_dbt_macro_uses_the_same_rule():
    sql_rx = re.search(r"inline_timestamp_regex\(\) -%\}\n(.+)\n", MACRO.read_text()).group(1)
    for s in ("[0:04:18]", "[04:18]", "[7:30 p.m.]", "0:04:18", "[123:04]", "{00:04:18}"):
        assert bool(re.fullmatch(sql_rx, s)) == bool(t._INLINE_STAMP.fullmatch(s)), s
    assert f"1, {t._STAMP_PROBE_CHARS})" in MACRO.read_text()
