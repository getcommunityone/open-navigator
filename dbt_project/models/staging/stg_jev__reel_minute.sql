/*
    Staging (#5743): Jev's reading of whether a 2-to-4-mention Reels topic minute is genuinely about its topic.
    GRAIN: one row per (video_id, topic_id, start_seconds, question_version).
    Landed by ``python -m llm.typesafe.screen_reel_minutes`` into ``bronze.bronze_reel_minute_jev``.

    Jev only answers whether the spoken minute is about the topic (a probability in [0, 1]). It never overrides any
    safety, privacy, school, youth, or meeting-kind rule in ``int_reel_topic_clip``.

    The bronze table may be missing before the first run; the model then builds empty.
*/

{%- set src = source('bronze', 'bronze_reel_minute_jev') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    video_id::text                   as video_id,
    topic_id::integer                as topic_id,
    start_seconds::numeric(12, 3)    as start_seconds,
    question_version::text           as question_version,
    about_topic_p::double precision  as about_topic_p,
    model::text                      as model,
    screened_at::timestamptz         as screened_at
from {{ src }}
where nullif(trim(video_id), '') is not null
  and topic_id is not null
  and start_seconds is not null
  and nullif(trim(question_version), '') is not null
  and about_topic_p is not null
{% else %}
select
    null::text as video_id,
    null::integer as topic_id,
    null::numeric(12, 3) as start_seconds,
    null::text as question_version,
    null::double precision as about_topic_p,
    null::text as model,
    null::timestamptz as screened_at
where false
{% endif %}
