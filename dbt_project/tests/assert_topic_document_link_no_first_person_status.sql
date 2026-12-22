-- #4636, #1135: on sensitive topics no served document evidence passage quotes a speaker about their own status
-- (housing, immigration, health or addiction, being a victim). Rows returned = failures.
select topic_document_link_id, topic_id, event_meeting_document_id
from {{ ref('topic_document_link') }}
where topic_id in ({{ sensitive_topic_ids() }})
  and evidence_passage is not null
  and regexp_replace(evidence_passage, '</?mark>', '', 'g') ~* {{ first_person_status_regex() }}
