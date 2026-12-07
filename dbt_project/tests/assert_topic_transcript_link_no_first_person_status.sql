-- #1135: on sensitive topics no served evidence passage quotes a speaker about their own status (housing,
-- immigration, health or addiction, being a victim). Rows returned = failures. Rule: macros/sensitive_topic_evidence.sql.
select topic_transcript_link_id, topic_id, video_id
from {{ ref('topic_transcript_link') }}
where topic_id in ({{ sensitive_topic_ids() }})
  and evidence_passage is not null
  and regexp_replace(evidence_passage, '</?mark>', '', 'g') ~* {{ first_person_status_regex() }}
