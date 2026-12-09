"""#2727: every quote picker selects start_seconds and, among equally ranked candidates, puts a timed one first."""

from __future__ import annotations

from api.routes import topics


def _flat(sql: str) -> str:
    return " ".join(sql.split())


def test_every_picker_selects_the_start_second():
    for name in (
        "_TOPIC_MEETINGS_SQL",
        "_TOPIC_NEWEST_PER_STATE_SQL",
        "_TOPIC_NEWEST_PER_STATE_FALLBACK_SQL",
        "_TOPIC_QUOTES_PER_STATE_SQL",
        "_TOPIC_QUOTES_PER_STATE_FALLBACK_SQL",
    ):
        assert "start_seconds" in getattr(topics, name), name


def test_state_pickers_put_a_timed_quote_first_after_the_quality_keys_and_before_recency():
    newest = _flat(topics._TOPIC_NEWEST_PER_STATE_SQL)
    assert "ELSE 2 END, (l.start_seconds IS NULL), l.event_date DESC" in newest
    quotes = _flat(topics._TOPIC_QUOTES_PER_STATE_SQL)
    assert "ORDER BY tier, (start_seconds IS NULL), event_date DESC" in quotes
    assert "ORDER BY tier, stance_rn, (start_seconds IS NULL), event_date DESC" in quotes
    assert "ORDER BY (start_seconds IS NULL), event_date DESC" in _flat(topics._TOPIC_QUOTES_PER_STATE_FALLBACK_SQL)
    assert "(l.start_seconds IS NULL), l.event_date DESC" in _flat(topics._TOPIC_NEWEST_PER_STATE_FALLBACK_SQL)


def test_people_sort_prefers_a_timed_passage_after_rank_and_person_but_the_chronological_list_is_untouched():
    items = _flat(topics._SAID_ITEMS_SQL)
    assert "said.has_person THEN 0 ELSE 1 END, CASE WHEN $6::text = 'people' AND said.start_seconds IS NOT NULL THEN 0 ELSE 1 END, said.event_date DESC" in items
    assert "start_seconds IS NULL" not in _flat(topics._TOPIC_MEETINGS_SQL)


def test_said_card_passes_the_start_second_through():
    row = {
        "video_id": "v", "event_title": "t", "event_date": None, "state_code": "AL", "state": "Alabama", "city": None,
        "jurisdiction_name": "X", "video_url": "https://www.youtube.com/watch?v=abcdefghijk", "evidence_passage": "a",
        "n_keyword_hits": 1, "start_seconds": 61.5,
    }
    assert topics.said_meeting(row).start_seconds == 61.5
    assert topics.said_meeting({**row, "start_seconds": None}).start_seconds is None
