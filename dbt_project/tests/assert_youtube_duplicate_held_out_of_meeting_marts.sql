{{ config(severity='error', tags=['data_centers']) }}

/*
#3010: the same meeting uploaded on two YouTube channels was counted twice. Fails (one row per offence) when:
  - two recordings of one government, dated within 3 days, whose captions overlap by 0.9 or more (the head/tail
    score of int_meeting_copy__youtube_pair) are BOTH still served in data_center_meeting_mention or meeting_comment;
  - any recording that int_duplicate_youtube_recording holds out is still served in data_center_meeting_mention,
    data_center_meeting_lean, data_center_meeting_position, data_center_comment or meeting_comment; or
  - a recording is its own kept recording's duplicate (a chain left unresolved).
Output: one row per offending (check, table, video ids).
*/

with served as (
    select 'data_center_meeting_mention' as served_table, video_id from {{ ref('data_center_meeting_mention') }}
    union
    select 'meeting_comment', video_id from {{ ref('meeting_comment') }}
),

both_kept as (
    select s1.served_table, p.kept_video_id, p.duplicate_video_id
    from {{ ref('int_meeting_copy__youtube_pair') }} as p
    join served as s1 on s1.video_id = p.kept_video_id
    join served as s2 on s2.video_id = p.duplicate_video_id and s2.served_table = s1.served_table
    where p.score >= 0.9
)

select 'two_kept_overlap_0.9' as failed_check, served_table, kept_video_id as video_id, duplicate_video_id as other_video_id
from both_kept

union all
select 'duplicate_served', t.served_table, t.video_id, d.kept_video_id
from (
    select 'data_center_meeting_mention' as served_table, video_id from {{ ref('data_center_meeting_mention') }}
    union all select 'data_center_meeting_lean', video_id from {{ ref('data_center_meeting_lean') }}
    union all select 'data_center_meeting_position', video_id from {{ ref('data_center_meeting_position') }}
    union all select 'data_center_comment', video_id from {{ ref('data_center_comment') }}
    union all select 'meeting_comment', video_id from {{ ref('meeting_comment') }}
) as t
join {{ ref('int_duplicate_youtube_recording') }} as d on d.duplicate_video_id = t.video_id

union all
select 'kept_is_duplicate', 'int_duplicate_youtube_recording', d.duplicate_video_id, d.kept_video_id
from {{ ref('int_duplicate_youtube_recording') }} as d
join {{ ref('int_duplicate_youtube_recording') }} as k on k.duplicate_video_id = d.kept_video_id
