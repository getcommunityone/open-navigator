{{ config(severity='warn') }}
-- warn, not error, until the owner has run the one-time cleanup (#1771); then raise it to error.
-- #1771: no served meeting may come from a YouTube channel the classifier positively flags
-- (is_junk is true or is_government is false). Returns the offending meetings; the test passes at 0 rows.
--
-- EXPECTED TO FAIL (73 rows, from 13 channels, measured 2026-12-04) until the one-time cleanup has run:
--   python -m ingestion.youtube.purge_gated_meetings --apply
-- event_meeting is append-only, so the gate in event_meeting.sql stops new rows but does not remove old ones.

select
    m.event_meeting_id,
    m.video_id,
    g.channel_id
from {{ ref('event_meeting') }} m
inner join {{ ref('int_youtube_gated_video') }} g
    on g.video_id = m.video_id
