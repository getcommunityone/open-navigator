{{ config(tags=['topic', 'transcript'], severity='error') }}

-- #3462: a topic link carries its meeting's current place. Any row returned is a link whose state or government
-- disagrees with int_transcript_keyword_topic (the incremental build used to keep a link's old place).
select x.topic_id, x.video_id, x.state_code as link_state, l.state_code as keyword_state,
       x.jurisdiction_name as link_place, l.jurisdiction_name as keyword_place
from {{ ref('topic_transcript_link') }} as x
join {{ ref('int_transcript_keyword_topic') }} as l
  on l.video_id = x.video_id and l.topic_id::integer = x.topic_id
where x.state_code is distinct from l.state_code or x.jurisdiction_name is distinct from l.jurisdiction_name
