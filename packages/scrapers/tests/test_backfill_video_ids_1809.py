"""backfill_transcripts --video-ids-file restricts the run to chosen videos (#1809).

No database or network: the cursor is a stub that records the SQL it is given.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from scrapers.youtube import backfill_transcripts as bt


def test_read_video_ids_file_skips_blanks_comments_and_duplicates(tmp_path: Path) -> None:
    f = tmp_path / "ids.txt"
    f.write_text(
        "# top-5 newest meetings without a transcript\n"
        "dQw4w9WgXcQ\n"
        "\n"
        "UKsRaQSEQJg  # Grande Prairie\n"
        "https://www.youtube.com/watch?v=CaDLf-XF0OA\n"
        "dQw4w9WgXcQ\n"
        "not-an-id\n",
        encoding="utf-8",
    )
    assert bt.read_video_ids_file(f) == ["dQw4w9WgXcQ", "UKsRaQSEQJg", "CaDLf-XF0OA"]


def test_read_video_ids_file_with_no_ids_raises(tmp_path: Path) -> None:
    f = tmp_path / "empty.txt"
    f.write_text("# nothing here\n\n", encoding="utf-8")
    with pytest.raises(ValueError):
        bt.read_video_ids_file(f)


class _Cursor:
    def __init__(self) -> None:
        self.sql = ""
        self.params: list[Any] = []

    def execute(self, sql: str, params: list[Any]) -> None:
        self.sql, self.params = sql, params

    def fetchall(self) -> list[dict]:
        return []

    def close(self) -> None:
        pass


class _Conn:
    def __init__(self) -> None:
        self.cur = _Cursor()

    def cursor(self, cursor_factory: Any = None) -> _Cursor:
        return self.cur


def test_video_ids_add_an_any_filter_and_keep_the_ordering() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn, limit=5, video_ids=["dQw4w9WgXcQ", "UKsRaQSEQJg"])
    sql, params = conn.cur.sql, conn.cur.params
    assert "u.video_id = ANY(%s)" in sql
    assert ["dQw4w9WgXcQ", "UKsRaQSEQJg"] in params
    assert "ORDER BY (a.video_id IS NOT NULL)" in sql
    assert params[-1] == 5  # LIMIT stays last


def test_without_video_ids_the_query_is_unchanged() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn)
    assert "u.video_id = ANY" not in conn.cur.sql


def test_animal_board_meetings_sort_ahead_of_the_general_queue_4333() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn)
    sql = conn.cur.sql
    assert "ORDER BY (a.video_id IS NOT NULL)," in sql
    assert sql.index("animal|shelter") < sql.index("u.source_priority ASC")


def test_animal_board_title_regex_uses_whole_words_4333() -> None:
    import re

    def hit(title: str) -> bool:
        # Python \b stands in for Postgres \m / \M
        rx = bt.ANIMAL_BOARD_TITLE_RE.replace(r"\m", r"\b").replace(r"\M", r"\b")
        promo = bt.ANIMAL_BOARD_PROMO_RE.replace(r"\m", r"\b").replace(r"\M", r"\b")
        return bool(re.search(rx, title, re.I)) and not re.search(promo, title, re.I)

    assert hit("Animal Shelter Advisory Committee 12/09/2026")
    assert hit("Wilson County Animal Control Committee - November 3, 2026")
    assert not hit("Adoptable pets highlights from the shelter")
    assert not hit("City Council Christmas tree lighting")
