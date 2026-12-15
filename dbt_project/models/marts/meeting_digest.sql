/*
    gold.meeting_digest — one Haiku digest per meeting transcript (#3556). Grain: one row per event_document_id, the
    newest digest whose code checks passed (stg_meeting_digest.is_latest), joined to the transcript's own row in
    event_documents for its date, place and recording link. Built from python -m llm.claude.meeting_digest.

    summary is at most 80 words and names no resident (the prompt's rule). decisions and topics stay jsonb:
    decisions = [{title, outcome passed|failed|tabled|unknown, vote}], topics = curated topic query_ids the meeting
    substantively discussed. Gold only: not in the public publish list (publish_public_serving) yet.

    SOURCE: video_id and video_url point to the recording; read_at says when the digest was made.
    PK : event_document_id
    FK : event_document_id -> event_documents
*/

{{ config(materialized='table') }}

select
    g.event_document_id,
    g.video_id,
    g.prompt_version,
    g.model,
    g.summary,
    g.is_public_meeting,
    g.body_heard,
    g.decisions,
    jsonb_array_length(g.decisions)::integer                            as decision_count,
    g.topics,
    jsonb_array_length(g.statements)::integer                           as statement_count,
    g.truncated,
    d.event_title,
    d.event_date,
    d.jurisdiction_name,
    d.jurisdiction_type,
    d.city,
    d.state_code,
    d.state,
    d.video_url,
    g.cost_usd,
    g.read_at
from {{ ref('stg_meeting_digest') }} as g
inner join {{ ref('event_documents') }} as d
    on d.event_document_id = g.event_document_id
where g.is_latest
