{{ config(materialized='table', tags=['marts', 'data_centers', 'serving']) }}

/*
    Every decision a local meeting took on a data center item, contested or not (#933): topic_decision's data center rows
    (#6040). The rules (which headlines count, one action listed once, votes, vote_side, Open Publica) live there, so the
    topic and this table can't disagree. Rebuild topic_decision first.
    Grain: one row per decision. PK data_center_decision_id = the source row's own id (event_decision_id,
    event_uncontested_item_id or openpublica_meeting_vote_id). FK event_meeting_id -> event_meeting.
    Design: web_docs/docs/development/data-center-who-spoke-up.md, shared-topic-tables.md
*/

select
    decision_id as data_center_decision_id,
    event_meeting_id, contested, item_id, headline, outcome, votes_for, votes_against, vote_text, vote_side, meeting_date,
    jurisdiction_name, state_code, state, video_id, video_url, decision_url, source, meeting_id
from {{ ref('topic_decision') }}
where topic_id = 100001  -- Data centers
