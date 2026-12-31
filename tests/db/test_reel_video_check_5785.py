"""Which clip videos are looked at, and what their answers keep, on a real Postgres (#5785). The ids are test stand-ins."""

from __future__ import annotations

import psycopg2
from scrapers.youtube import check_reel_thumbnails as crt


def test_new_videos_come_first_then_old_answers_and_a_gone_video_is_asked_for_again(seeded_db) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        # One transaction, rolled back at the end: nothing is left for the other tests.
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS bronze")
            cur.execute("CREATE TABLE public.reel (video_id text, player text, meeting_date date)")
            cur.execute(crt.CREATE_SQL)
            cur.execute("""
                INSERT INTO public.reel VALUES
                    ('older', 'youtube', '2026-01-05'), ('newer', 'youtube', '2026-12-05'), ('newer', 'youtube', '2026-12-05'),
                    ('fresh_ok', 'youtube', '2026-12-20'), ('stale_ok', 'youtube', '2026-12-21'),
                    ('openpublica:1', 'file', '2026-12-30')
            """)
            row = {"http_status": 200, "reason": "ok"}
            cur.execute("SELECT now() - interval '1 day', now() - interval '40 days', now() - interval '50 days'")
            yesterday, stale, older = cur.fetchone()
            for vid, gone, at in (("fresh_ok", False, yesterday), ("stale_ok", False, stale), ("gone_left_reel", True, older)):
                cur.execute(crt.UPSERT_SQL, {**row, "video_id": vid, "gone": gone, "checked_at": at})
            cur.execute(*crt.select_reel_video_ids_sql(10))
            assert [r[0] for r in cur.fetchall()] == ["newer", "older", "gone_left_reel", "stale_ok"]
            cur.execute(*crt.select_reel_video_ids_sql(1))
            assert [r[0] for r in cur.fetchall()] == ["newer"]

            # The video is public again: one row, with the newest answer.
            cur.execute(crt.UPSERT_SQL, {**row, "video_id": "gone_left_reel", "gone": False, "checked_at": yesterday})
            cur.execute(f"SELECT gone FROM {crt.TABLE} WHERE video_id = 'gone_left_reel'")
            assert cur.fetchall() == [(False,)]
    finally:
        conn.rollback()
        conn.close()
