{{ config(severity='warn') }}

-- #3010: a meeting recorded twice (two channels, or a clip of one item) has its comments and data center passages from one
-- recording. Lists the pairs of which a mart holds both recordings.
-- A warning, not an error: the nightly run scores new pairs (int_meeting_copy__youtube_overlap), but these two marts are
-- rebuilt by hand, so a pair found since then stays until the next rebuild. Right after a rebuild this returns 0 rows;
-- the rule itself is held by the models' unit tests.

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
