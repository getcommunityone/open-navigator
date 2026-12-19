-- #545, #1135: on the sensitive immigration policy question, no stored document evidence
-- passage quotes a speaker about their own status (housing, immigration, health/addiction, victim).
-- Rows returned = failures.
select question_document_link_id, question_id, event_meeting_document_id
from {{ ref('question_document_link') }}
where question_id = md5('public_safety|Should the jurisdiction cooperate with federal immigration enforcement?')
  and evidence_passage is not null
  and regexp_replace(evidence_passage, '</?mark>', '', 'g') ~* {{ first_person_status_regex() }}
