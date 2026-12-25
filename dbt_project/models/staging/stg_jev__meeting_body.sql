/*
    Staging: Jev's governing-body type classification for untyped recorded meetings, one row per video_id.
    Landed by ``llm.typesafe.classify_meeting_body``.

    The bronze table may be missing in a fresh warehouse; the model then builds empty with the same typed columns.
*/

{%- set src = source('bronze', 'bronze_meeting_body_jev') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    video_id::text                       as video_id,
    question_version::text               as question_version,
    model::text                          as model,
    body_type::text                      as body_type,
    body_type_confidence::double precision as body_type_confidence,
    body_type_probabilities::jsonb       as body_type_probabilities,
    coalesce(has_transcript, false)::boolean as has_transcript,
    classified_at::timestamptz           as classified_at
from {{ src }}
where nullif(trim(video_id), '') is not null
{% else %}
select
    null::text             as video_id,
    null::text             as question_version,
    null::text             as model,
    null::text             as body_type,
    null::double precision as body_type_confidence,
    null::jsonb            as body_type_probabilities,
    null::boolean          as has_transcript,
    null::timestamptz      as classified_at
where false
{% endif %}
