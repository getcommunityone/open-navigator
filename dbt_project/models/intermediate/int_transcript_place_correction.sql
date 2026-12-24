{{ config(
    materialized='table',
    indexes=[{'columns': ['video_id'], 'unique': True}],
) }}

/*
    Recordings whose transcript names the wrong state, with the reviewed one (#5237).
    Grain: one row per video_id. PK: video_id.

    int_recorded_meeting__placed applies the reviewed corrections (#4669, #4678, #4810), so the recorded meetings are placed
    right. Topic links take their place from event_documents, which keeps the source's: Hammond, Indiana meetings counted
    for Illinois. int_transcript_keyword_topic, topic_transcript_link and topic_meeting read this table, so a topic count
    and the recorded meetings it is divided by sit in the same state.

    Only differences are kept, so it stays small. It can't come from int_recorded_meeting itself: that model leaves out
    student_event_video, which is built from the topic links.
*/

with transcript as (
    -- the same transcript int_transcript_keyword_topic places a recording by: the longest
    select distinct on (d.video_id)
        d.video_id,
        d.state_code
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.state_code is not null
    order by d.video_id, d.content_length desc nulls last
)

select
    t.video_id::text   as video_id,
    p.state_code::text as state_code,
    p.state::text      as state
from transcript as t
inner join {{ ref('int_recorded_meeting__placed') }} as p on p.video_id = t.video_id
where p.state_code is not null
  and p.state_code <> t.state_code
