{% macro topic_passage_sync() -%}
{#-
    Post-hook for the incremental topic_passage (#1364). Keeps it equal to a full rebuild without cutting passages again:
      1. passages of links no longer in topic_transcript_link, or older than the period kept (var topic_passage_months,
         12), are removed;
      2. state_code and state follow the link.
    On a first (non-incremental) build both are no-ops.
-#}
delete from {{ this }} t
where not exists (
    select 1 from {{ ref('topic_transcript_link') }} l
    where l.topic_id = t.topic_id and l.video_id = t.video_id
      and l.event_date >= current_date - interval '{{ var('topic_passage_months', 12) | int }} months'
);

update {{ this }} t
set state_code = l.state_code,
    state = l.state
from {{ ref('topic_transcript_link') }} l
where l.topic_id = t.topic_id
  and l.video_id = t.video_id
  and (t.state_code, t.state) is distinct from (l.state_code::text, l.state::text)
{%- endmacro %}
