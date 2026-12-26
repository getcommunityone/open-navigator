-- #2931: a recorded meeting that says "data center" is on the data center list even when its video is LocalView's and isn't
-- in our own YouTube catalog. Held-out recordings (school boards, videos that aren't meetings, gated channels) stay out,
-- and a duplicate recording of a meeting already listed under its twin stays out (#3010, #5369).
-- Returns each recorded LocalView meeting with a data center passage and no row (directly or via its duplicate twin) in
-- data_center_meeting_mention.
select r.video_id, r.title, r.state_code
from {{ ref('int_recorded_meeting') }} as r
where r.video_id in (
        select p.video_id from {{ ref('int_data_center_transcript__passage') }} as p
        where p.passage_text ~* '\mdata[ -]?cent(er|re)'
    )
    and not exists (
        select 1 from {{ source('bronze', 'bronze_event_youtube') }} as b where b.video_id = r.video_id
    )
    and not exists (select 1 from {{ ref('int_school_board_recording') }} as s where s.video_id = r.video_id)
    and not exists (select 1 from {{ ref('int_not_a_meeting_recording') }} as n where n.video_id = r.video_id)
    and not exists (
        select 1
        from intermediate.int_localview_youtube_video_channels as lv
        inner join {{ ref('int_youtube_gated_channel') }} as g on g.channel_id = lv.channel_id
        where lv.video_id = r.video_id
    )
    and not exists (select 1 from {{ ref('data_center_meeting_mention') }} as m where m.video_id = r.video_id)
    and not exists (
        select 1
        from {{ ref('int_meeting_copy__youtube_direct') }} as d
        inner join {{ ref('data_center_meeting_mention') }} as m on m.video_id = d.other_id
        where d.video_id = r.video_id
    )
