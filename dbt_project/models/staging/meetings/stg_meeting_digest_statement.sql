{{ config(materialized='view') }}

/*
    Staging (#3556): one FOR or AGAINST statement of a meeting digest, typed. One row per (event_document_id,
    prompt_version, ordinal), ordinal being the statement's place (from 1) in the digest's statements list. The quote
    passed the verbatim check and the speaker the privacy guard in llm.claude.meeting_digest.clean_digest.
    cause and moral_evaluation (#3595, prompt file version 2 and later) are the speaker's cause and judgment, one short
    plain sentence each, null when the speaker gave none; a statement whose quote failed the check was dropped whole.
*/

select
    g.event_document_id,
    g.prompt_version,
    g.is_latest,
    s.ordinal::integer                                                  as ordinal,
    nullif(trim(s.value ->> 'proposition_slug'), '')::text              as proposition_slug,
    nullif(trim(s.value ->> 'topic_query_id'), '')::text                as topic_query_id,
    nullif(trim(s.value ->> 'side'), '')::text                          as side,
    nullif(trim(s.value ->> 'quote'), '')::text                         as quote,
    nullif(trim(s.value ->> 'speaker'), '')::text                       as speaker_display,
    nullif(trim(s.value ->> 'speaker_role'), '')::text                  as speaker_role,
    nullif(trim(s.value ->> 'reason_slug'), '')::text                   as reason_slug,
    round((s.value ->> 'start_seconds')::numeric)::integer              as start_seconds,
    nullif(trim(s.value ->> 'cause'), '')::text                         as cause,
    nullif(trim(s.value ->> 'moral_evaluation'), '')::text              as moral_evaluation
from {{ ref('stg_meeting_digest') }} as g
cross join lateral jsonb_array_elements(g.statements) with ordinality as s(value, ordinal)
