{{ config(materialized='view') }}

/*
    Staging (#3556): one Haiku meeting digest of a text transcript, typed. One row per (event_document_id,
    prompt_version) that llm.claude.meeting_digest stored with status 'ok' (its code checks passed: schema, verbatim
    quotes, residents as "First L." or "a resident"). is_latest marks the one row per event_document_id the marts read:
    the newest ok digest across prompt versions, so a re-read under a new prompt replaces the old one. All JSON
    extraction is here; decisions, topics and statements stay jsonb for the marts.
*/

select
    d.event_document_id::bigint                                         as event_document_id,
    d.prompt_version::text                                              as prompt_version,
    d.video_id::text                                                    as video_id,
    d.model::text                                                       as model,
    d.batch_id::text                                                    as batch_id,
    row_number() over (
        partition by d.event_document_id order by d.created_at desc, d.prompt_version desc
    ) = 1                                                               as is_latest,
    nullif(trim(d.json ->> 'summary'), '')::text                        as summary,
    (d.json ->> 'is_public_meeting')::boolean                           as is_public_meeting,
    nullif(trim(d.json ->> 'body'), '')::text                           as body_heard,
    coalesce(d.json -> 'decisions', '[]'::jsonb)                        as decisions,
    coalesce(d.json -> 'topics', '[]'::jsonb)                           as topics,
    coalesce(d.json -> 'statements', '[]'::jsonb)                       as statements,
    coalesce(d.checks, '{}'::jsonb)                                     as checks,
    d.truncated                                                         as truncated,
    d.input_tokens::integer                                             as input_tokens,
    d.output_tokens::integer                                            as output_tokens,
    d.cost_usd::numeric(10, 6)                                          as cost_usd,
    d.created_at                                                        as read_at
from {{ source('bronze', 'bronze_meeting_digest') }} as d
where d.status = 'ok' and d.json is not null
