"""Open Publica meetings ('openpublica:<id>' video ids) never link to a broken YouTube page (#2943)."""

from __future__ import annotations

from api.provenance import build_provenance
from api.routes import governing_bodies, read_review
from api.routes.data_centers import JobClaimScope, build_caption_shape_queries
from api.topic_readings import youtube_watch_url

OP = "openpublica:abc123"


def test_youtube_watch_url_is_none_for_an_open_publica_key() -> None:
    assert youtube_watch_url(OP) is None
    assert youtube_watch_url("dQw4w9WgXcQ") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_caption_quotes_link_open_publica_rows_to_their_mention_recording() -> None:
    _, _, quotes_sql, _ = build_caption_shape_queries(JobClaimScope(level="national"), 10, 0, False)
    assert "c.video_id LIKE 'openpublica:%'" in quotes_sql and "data_center_meeting_mention" in quotes_sql
    assert "c.video_id ~ '^[A-Za-z0-9_-]+$'" in quotes_sql


def test_governing_body_meetings_build_a_youtube_link_only_for_a_youtube_id() -> None:
    sql = governing_bodies._MEETINGS_SQL
    assert "COALESCE(video_url" in sql and "video_id ~ '^[A-Za-z0-9_-]+$'" in sql


def test_read_review_role_rows_guard_the_youtube_link() -> None:
    assert "t.video_id ~ '^[A-Za-z0-9_-]+$'" in read_review._ROLE_BASE


def test_provenance_has_no_youtube_link_for_an_open_publica_key() -> None:
    p = build_provenance({"analysis_tier": "full"}, video_id=OP)
    assert p is not None and p.video_url is None
