{{ config(tags=['topic', 'transcript'], severity='error') }}

{#- #3462: a topic link's place is its transcript's place, with any reviewed state override from
    int_transcript_place_correction (#5237, #5335). Links follow int_transcript_keyword_topic (topic_link_sync),
    which follows event_documents + int_transcript_place_correction (keyword_topic_sync); a stale step in that chain
    put Indiana, Michigan, Georgia, Tennessee and Maryland meetings on other states' maps. Fails on any link whose
    state or place differs from the keyword table or from event_documents (after reviewed state correction). -#}

select x.topic_id, x.video_id, x.state_code as link_state, l.state_code as keyword_state,
       coalesce(pc.state_code, d.state_code) as doc_state,
       x.jurisdiction_name as link_place, l.jurisdiction_name as keyword_place, d.jurisdiction_name as doc_place
from {{ ref('topic_transcript_link') }} as x
join {{ ref('int_transcript_keyword_topic') }} as l
  on l.video_id = x.video_id and l.topic_id::integer = x.topic_id
left join {{ ref('event_documents') }} as d
  on d.video_id = x.video_id and d.document_type = 'transcript'
left join {{ ref('int_transcript_place_correction') }} as pc
  on pc.video_id = d.video_id
where (x.state_code, x.jurisdiction_name) is distinct from (l.state_code, l.jurisdiction_name)
   or (d.video_id is not null
       and (x.state_code, x.jurisdiction_name)
           is distinct from (coalesce(pc.state_code, d.state_code)::text, d.jurisdiction_name::text))
