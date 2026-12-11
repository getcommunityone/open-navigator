/*
    A topic with transcript links has place rows (#1776).

    The Alabama map for Traffic safety was drawn as the state's outline because topic_place_meeting had no row for
    topic 100010, though its 600 Alabama links each carry a place. The gap was in the build, not in the record. This
    fails, one row per topic, when a topic has links in topic_transcript_link and no row in topic_place_meeting, so a
    topic's county map can't silently fall back to the outline again.
*/
select
    l.topic_id,
    count(distinct l.video_id) as linked_meetings
from {{ ref('topic_transcript_link') }} as l
where l.state_code is not null
  and not exists (
      select 1 from {{ ref('topic_place_meeting') }} as p where p.topic_id = l.topic_id
  )
group by l.topic_id
