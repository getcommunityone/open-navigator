"""Which clips play from archive.org and which leave Reels, on a real Postgres (#6010). Every row is a test stand-in."""

from __future__ import annotations

import re
from pathlib import Path

import psycopg2
from scrapers.youtube import check_reel_embeds as cre

REEL_SQL = Path(__file__).parents[2] / "dbt_project/models/marts/reel.sql"
COLUMNS = {
    "reel_id": "text", "kind": "text", "event_decision_id": "text", "event_meeting_id": "int", "jurisdiction_id": "text",
    "video_id": "text", "player": "text", "media_url": "text", "window_start_seconds": "numeric", "clip_start_seconds": "numeric",
    "clip_end_seconds": "numeric", "discussion_end_seconds": "numeric", "headline": "text", "outcome": "text", "vote_yes": "int",
    "vote_no": "int", "topic_mentions": "int", "matched_phrases": "text[]", "viral_category": "text", "viral_view_count": "bigint",
    "viral_source_url": "text", "viral_checked_date": "date",
    "pair_id": "text", "side": "text", "side_label": "text", "decided_date": "date", "jurisdiction_name": "text", "state_code": "text", "state": "text",
    "body_name": "text", "meeting_date": "date", "meeting_clip_number": "int",
}  # fmt: skip


def _final_select() -> str:
    """The model's last step, with each ref as a table of the test's own."""
    sql = REEL_SQL.read_text()
    sql = sql[sql.index("select * from side\n)") + len("select * from side\n)") :]
    return re.sub(r"\{\{ ref\('(\w+)'\) \}\}", r"\1", sql)


def test_a_blocked_clip_plays_its_copy_at_the_right_second_or_leaves(seeded_db) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE TEMP TABLE all_clips ({', '.join(f'{c} {t}' for c, t in COLUMNS.items())})")
            cur.execute("CREATE TEMP TABLE stg_youtube__embed_blocked (video_id text, media_url text)")
            cur.execute("CREATE TEMP TABLE stg_youtube__video_gone (video_id text)")
            cur.execute("""CREATE TEMP TABLE youtube_archive_copy_seed
                (video_id text, media_url text, offset_seconds numeric, valid_from_seconds numeric, valid_to_seconds numeric)""")
            for reel, video, player, url, start in (
                ("plays", "ok", "youtube", None, 10),
                ("copy", "blocked", "youtube", None, 10),
                ("nocopy", "blocked2", "youtube", None, 10),
                ("shifted", "trimmed", "youtube", None, 100),
                ("unchecked", "trimmed", "youtube", None, 500),
                ("gone", "gone", "youtube", None, 10),
                ("file", "openpublica:1", "file", "https://archive.org/download/f/f.mp4", 10),
            ):
                cur.execute(
                    "INSERT INTO all_clips (reel_id, video_id, player, media_url, event_meeting_id, clip_start_seconds, clip_end_seconds)"
                    " VALUES (%s, %s, %s, %s, 7, %s, %s)",
                    [reel, video, player, url, start, start + 60],
                )
            cur.execute("""INSERT INTO stg_youtube__embed_blocked VALUES
                ('blocked', 'https://archive.org/download/b/b.mp4'), ('blocked2', NULL), ('trimmed', NULL)""")
            cur.execute("INSERT INTO stg_youtube__video_gone VALUES ('gone')")
            # 'ok' has a reviewed copy too: it isn't blocked, so YouTube still plays it.
            cur.execute("""INSERT INTO youtube_archive_copy_seed VALUES
                ('trimmed', 'https://archive.org/download/t/t.mp4', 281.5, 90, 200),
                ('ok', 'https://archive.org/download/ok/ok.mp4', 5, 0, 200)""")
            cur.execute(f"SELECT reel_id, player, media_url, media_offset_seconds, clip_start_seconds, event_meeting_id FROM ({_final_select()}) r ORDER BY 1")
            assert [(r[0], r[1], r[2], float(r[3]), float(r[4]), r[5]) for r in cur.fetchall()] == [
                ("copy", "file", "https://archive.org/download/b/b.mp4", 0, 10, 7),
                ("file", "file", "https://archive.org/download/f/f.mp4", 0, 10, 7),
                ("plays", "youtube", None, 0, 10, 7),
                ("shifted", "file", "https://archive.org/download/t/t.mp4", 281.5, 100, 7),
            ]
    finally:
        conn.rollback()
        conn.close()


def test_blocked_videos_that_left_the_youtube_player_are_asked_about_again(seeded_db) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS bronze")
            cur.execute("CREATE TABLE public.reel (video_id text, player text, meeting_date date)")
            cur.execute(cre.CREATE_SQL)
            cur.execute("""INSERT INTO public.reel VALUES ('new', 'youtube', '2026-12-05'), ('fresh', 'youtube', '2026-12-06'),
                ('has_copy', 'file', '2026-12-07'), ('openpublica:1', 'file', '2026-12-08')""")
            cur.execute("SELECT now() - interval '1 day', now() - interval '9 days', now() - interval '10 days'")
            yesterday, stale, older = cur.fetchone()
            row = {"reason": "x", "duration_seconds": 60, "archive_url": None}
            for vid, ok, at in (("fresh", True, yesterday), ("has_copy", False, stale), ("left", False, older)):
                cur.execute(cre.UPSERT_SQL, {**row, "video_id": vid, "embeddable": ok, "checked_at": at})
            cur.execute(*cre.select_sql(10))
            assert [r[0] for r in cur.fetchall()] == ["new", "left", "has_copy"]
            cur.execute(cre.UPSERT_SQL, {**row, "video_id": "left", "embeddable": True, "checked_at": yesterday})
            cur.execute(*cre.select_sql(10))
            assert [r[0] for r in cur.fetchall()] == ["new", "has_copy"]
    finally:
        conn.rollback()
        conn.close()
