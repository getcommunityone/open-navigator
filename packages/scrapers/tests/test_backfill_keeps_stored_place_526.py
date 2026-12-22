"""#526: refilling a channel from the YouTube API keeps the place a video is already filed under.

``backfill_channel_from_api.upsert_rows`` used ``jurisdiction_id = COALESCE(EXCLUDED.jurisdiction_id, ...)``,
so the newest backfill took every video of a channel, last writer wins. It now uses the main loader's
keep rule (``_KEEP_OTHER_PLACE_SQL``, #778). Offline: a fake cursor records the SQL and parameters.
The behaviour on real Postgres is in ``tests/db/test_backfill_keeps_stored_place_526.py``.
"""

from __future__ import annotations

from scrapers.youtube import backfill_channel_from_api as bf
from scrapers.youtube import load_youtube_events_to_postgres as loader

GEO_COLUMNS = ("jurisdiction_id", "jurisdiction_name", "jurisdiction_type", "state_code", "state", "city")


class _Cur:
    def __init__(self) -> None:
        self.executed: list[tuple[str, dict]] = []
        self.rowcount = 1

    def execute(self, q: str, p: dict) -> None:
        self.executed.append((q, p))


class _Conn:
    def __init__(self) -> None:
        self.cur = _Cur()

    def cursor(self) -> _Cur:
        return self.cur

    def commit(self) -> None:
        pass


def _upsert(title: str) -> tuple[str, dict]:
    conn = _Conn()
    bf.upsert_rows(
        conn,
        [{"video_id": "v1", "title": title, "published_at": "2021-02-22T18:00:00Z"}],
        jurisdiction_id="winfield_0182992",
        jurisdiction_name="Winfield",
        jurisdiction_type="municipality",
        state_code="AL",
        state="Alabama",
        city="Winfield",
        channel_id="UCZ",
        channel_type="municipal",
    )
    return conn.cur.executed[0]


def test_upsert_keeps_stored_place_with_the_loaders_rule():
    query, _ = _upsert("Hamilton City Council Meeting 02/22/2021")
    assert "jurisdiction_id = COALESCE(EXCLUDED.jurisdiction_id" not in query
    for col in GEO_COLUMNS:
        assert f"{col} = CASE WHEN {loader._KEEP_OTHER_PLACE_SQL} THEN y.{col}" in query


def test_params_treat_the_refill_as_shared_and_read_the_title():
    _, params = _upsert("Hamilton City Council Meeting 02/22/2021")
    assert params["shared_channel"] is True
    assert params["title_names_jurisdiction"] is False  # names Hamilton, not Winfield
    _, params = _upsert("Winfield City Council Meeting 02/22/2021")
    assert params["title_names_jurisdiction"] is True
