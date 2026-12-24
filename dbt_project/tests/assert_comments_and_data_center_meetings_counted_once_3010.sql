-- #3010: a meeting recorded twice (two channels, or a clip of one item) has its comments and data center passages from one
-- recording. Fails when a mart holds both recordings of a pair.

select 'meeting_comment' as mart, d.video_id, d.other_id
from {{ ref('int_meeting_copy__youtube_direct') }} as d
where d.is_shorter
  and exists (select 1 from {{ ref('meeting_comment') }} as a where a.video_id = d.video_id)
  and exists (select 1 from {{ ref('meeting_comment') }} as b where b.video_id = d.other_id)
union all
select 'data_center_meeting_mention', d.video_id, d.other_id
from {{ ref('int_meeting_copy__youtube_direct') }} as d
where d.is_shorter
  and exists (select 1 from {{ ref('data_center_meeting_mention') }} as a where a.video_id = d.video_id)
  and exists (select 1 from {{ ref('data_center_meeting_mention') }} as b where b.video_id = d.other_id)
