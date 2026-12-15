"""The transcript job leaves out videos of gated channels (#3788).

A Spanish-language personal channel stored under Alicia, Arkansas cost the caption run 9 minutes on 2026-12-15.
The served meetings already drop channels the classifier flags (``int_youtube_gated_channel``, #1771); the
transcript job now applies the same rule when it picks a place's videos.
"""

from __future__ import annotations

from typing import Any, Self

import pytest
from scrapers.youtube import backfill_jurisdiction_transcripts as bf


class _Cur:
    def __init__(self, sink: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.sink = sink
        self.rows = rows

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.sink["sql"] = sql
        self.sink["params"] = params

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self.rows)


class _Conn:
    def __init__(self, sink: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.sink = sink
        self.rows = rows

    def cursor(self, **_k: Any) -> _Cur:
        return _Cur(self.sink, self.rows)

    def close(self) -> None:
        return None


def _capture(monkeypatch: pytest.MonkeyPatch, rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    import psycopg2

    sink: dict[str, Any] = {}
    monkeypatch.setattr(psycopg2, "connect", lambda *_a, **_k: _Conn(sink, rows or []))
    return sink


def test_gate_is_on_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "alicia_0500700", limit=10, skip_bronze=False)
    sql = sink["sql"]
    assert "bronze.bronze_youtube_channel_classification" in sql
    assert "gc.is_junk IS TRUE OR gc.is_government IS FALSE" in sql
    assert "NOT EXISTS" in sql
    # The gate filters before the per-place cap, so N stays N good videos.
    assert sql.index("bronze_youtube_channel_classification") < sql.index("LIMIT")
    # No extra placeholders: params are unchanged.
    assert sink["params"] == ["alicia_0500700", 10]


def test_gate_does_not_drop_unscored_channels() -> None:
    # A channel with no verdict (or both flags null) is not gated: only positive flags count.
    clause = bf.GATED_CHANNEL_CLAUSE
    assert "IS TRUE" in clause and "IS FALSE" in clause
    assert "IS NULL" not in clause and "IS NOT TRUE" not in clause


def test_gate_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "alicia_0500700", limit=10, skip_bronze=False, exclude_gated_channels=False)
    assert "bronze_youtube_channel_classification" not in sink["sql"]


def test_gate_composes_with_days_and_video_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    sink = _capture(monkeypatch)
    bf.fetch_pending_videos("dsn", "benson_0405770", limit=5, skip_bronze=True, days=14, video_id="VxKMJD51Ub0")
    assert sink["params"] == ["benson_0405770", "VxKMJD51Ub0", 14, 5]
    assert "bronze_youtube_channel_classification" in sink["sql"]

