/*
    gold.meeting_digest_statement — a FOR or AGAINST statement from a meeting digest (#3556). Grain: one row per
    statement of the meeting's digest in meeting_digest (at most 2 per question and side). Every row passed the code
    checks in llm.claude.meeting_digest: the quote is a verbatim substring of the transcript (whitespace normalised),
    holds no house number, email or phone, and its speaker is no child or student.

    PRIVACY (AGENTS.md): speaker_display is an official's or staff member's role and name as heard, or for anyone else
    "First L." or "a resident". quote is verbatim and stays in gold: before any of this is served, the quote_served
    allowlist rule of meeting_reading_side (macros/meeting_reading_name_filter.sql) must be applied to it.
    reason_slug is from the question_reason seed (the one reason list, #3566) for that question and side, or 'other'.
    cause and moral_evaluation (#3595) are the speaker's cause (step 2 of a frame) and judgment (step 3), one short plain
    sentence each in the speaker's direction, null when none was given; like the quote they stay in gold.

    PK : meeting_digest_statement_id = md5(event_document_id|proposition_slug|side|ordinal)
    FK : event_document_id -> meeting_digest; (topic_id, proposition_slug) -> topic_question
*/

{{ config(materialized='table') }}

select
    md5(
        s.event_document_id::text || '|' || s.proposition_slug || '|' || s.side || '|' || s.ordinal::text
    )                                                                   as meeting_digest_statement_id,
    s.event_document_id,
    m.video_id,
    q.topic_id,
    s.proposition_slug,
    s.topic_query_id,
    s.side,
    s.quote,
    s.speaker_display,
    s.speaker_role,
    s.reason_slug,
    s.start_seconds,
    s.ordinal,
    m.event_date,
    m.jurisdiction_name,
    m.city,
    m.state_code,
    m.state,
    m.video_url,
    s.cause,
    s.moral_evaluation
from {{ ref('stg_meeting_digest_statement') }} as s
inner join {{ ref('meeting_digest') }} as m
    on m.event_document_id = s.event_document_id and m.prompt_version = s.prompt_version
inner join {{ ref('topic_question') }} as q
    on q.proposition_slug = s.proposition_slug
