"""Jev transcript screen: --video-ids-file limits the screen to a chosen set (#1950).

No database or network: only the SQL builder and the file reader are exercised.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from llm.typesafe import screen_transcripts as st


def test_video_ids_add_an_any_filter() -> None:
    sql, params = st.select_sql(states=[], jurisdiction_id="", rescreen=False, video_ids=["dQw4w9WgXcQ"])
    assert "t.video_id = ANY(%s)" in sql
    assert ["dQw4w9WgXcQ"] in params
    # the current-question skip still applies
    assert st.QUESTION_VERSION in params


def test_without_video_ids_the_query_is_unchanged() -> None:
    sql, _ = st.select_sql(states=["AL"], jurisdiction_id="", rescreen=True)
    assert "t.video_id = ANY" not in sql


def test_read_video_ids_file(tmp_path: Path) -> None:
    f = tmp_path / "ids.txt"
    f.write_text("# five newest per AL place\ndQw4w9WgXcQ\n\nUKsRaQSEQJg  # x\ndQw4w9WgXcQ\nnot-an-id\n", encoding="utf-8")
    assert st.read_video_ids_file(str(f)) == ["dQw4w9WgXcQ", "UKsRaQSEQJg"]


def test_empty_file_raises(tmp_path: Path) -> None:
    f = tmp_path / "empty.txt"
    f.write_text("# none\n", encoding="utf-8")
    with pytest.raises(ValueError):
        st.read_video_ids_file(str(f))
