"""#1292: `GET /api/data-centers/meeting-mentions?group=meeting` lists one row per meeting and reports a `total`
equal to the "meetings" tile; `offset` pages either list. The DB layer is the fake from the meeting-mentions tests."""

from __future__ import annotations

from api.routes import data_centers as dc
from tests.test_api_data_center_meeting_mentions import _Conn, _item, get  # noqa: F401 (get is a fixture)


def test_grouped_query_takes_each_meetings_first_passage_newest_meeting_first() -> None:
    scope = dc.build_scope("AL", None, None)
    sql, params, counts_sql, counts_params = dc.build_mention_queries(scope, None, None, 25, group="meeting", offset=50)
    assert "DISTINCT ON (m.video_id)" in sql
    inner, outer = sql.split(") f ")
    assert "ORDER BY m.video_id, m.passage_index" in inner
    assert outer.startswith("ORDER BY f.meeting_date DESC NULLS LAST, f.video_id LIMIT $2 OFFSET $3")
    assert params == ["AL", 25, 50] and counts_params == ["AL"]
    assert "OFFSET" not in counts_sql and "count(DISTINCT m.video_id)::int AS meetings" in counts_sql


def test_passage_list_unchanged_on_the_first_page_and_pages_with_offset() -> None:
    scope = dc.build_scope("AL", None, None)
    first, params, _, _ = dc.build_mention_queries(scope, None, None, 25)
    assert "DISTINCT ON" not in first and "OFFSET" not in first and params == ["AL", 25]
    paged, params, _, _ = dc.build_mention_queries(scope, None, None, 25, offset=25)
    assert paged.endswith("LIMIT $2 OFFSET $3") and params == ["AL", 25, 25]


def test_total_is_meetings_when_grouped_else_passages() -> None:
    counts = dc.DataCenterMeetingMentionCounts(passages=30, meetings=4)
    assert dc.mention_total(counts, "meeting") == 4
    assert dc.mention_total(counts, "passage") == 30


def test_endpoint_reports_total_for_the_grouped_list(get) -> None:  # noqa: F811
    conn = _Conn(rows=[_item()], counts=[{"passages": 30, "meetings": 4, "site_specific": 0}])
    body = get(conn, {"state": "NC", "group": "meeting", "offset": 3, "limit": 1}).json()
    assert body["total"] == 4 == body["counts"]["meetings"]
    items_sql, params = conn.calls[0]
    assert "DISTINCT ON (m.video_id)" in items_sql and params == ("NC", 1, 3)


def test_endpoint_total_defaults_to_passages_and_is_null_for_map_quotes(get) -> None:  # noqa: F811
    counts = [{"passages": 30, "meetings": 4, "site_specific": 0}]
    assert get(_Conn(rows=[_item()], counts=counts)).json()["total"] == 30
    assert get(_Conn(rows=[_item()], counts=counts), {"quotes_per_state": 2}).json()["total"] is None


def test_bad_group_is_422(get) -> None:  # noqa: F811
    assert get(_Conn(), {"group": "speaker"}).status_code == 422
