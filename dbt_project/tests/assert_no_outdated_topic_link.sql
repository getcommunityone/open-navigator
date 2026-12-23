{{ config(tags=['topic', 'transcript'], severity='warn') }}

{#- #4667: every topic link is still in int_transcript_keyword_topic. topic_link_sync removes the ones that left, together
    with the speaker rows on them. A row here means its safety stop held: more than 5% of meeting_passage_speaker would
    have gone, so look at the keyword scan before removing anything. -#}

select t.topic_transcript_link_id, t.topic_id, t.video_id
from {{ ref('topic_transcript_link') }} as t
left join {{ ref('int_transcript_keyword_topic') }} as l
  on l.video_id = t.video_id and l.topic_id::integer = t.topic_id
where l.video_id is null
