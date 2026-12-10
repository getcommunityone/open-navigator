{{ config(materialized='view') }}

/*
    Staging (#3006): Jev's reading of one unit, typed. One row per (video_id, start_key, sent_text_sha256): the reading
    made with the question version read most recently for the topic, so a reworded question takes over as its rows
    land. A reading belongs to a unit when the meeting, where the unit starts and the hash of the exact text sent all
    match (never a speaker id), so it survives any rebuild that leaves the words alone.

    who / side come with their probability; asks_question_p and on_topic_p are P(yes). Nothing is thresholded here:
    data_center_unit_reading applies the 0.8 rule. Probabilities only; Jev writes no text.
    Builds as an empty, typed relation until `python -m llm.typesafe.unit_reading` first creates the table.
*/

{%- set bronze = source('bronze', 'bronze_meeting_unit_reading_jev') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

with src as (
    select * from {{ bronze }}
),

current_version as (
    select distinct on (topic_slug) topic_slug, question_version
    from (
        select topic_slug, question_version, max(screened_at) as last_screened_at
        from src
        group by topic_slug, question_version
    ) as v
    order by topic_slug, last_screened_at desc
)

select distinct on (s.topic_slug, s.video_id, s.start_key, s.sent_text_sha256)
    s.video_id::text                 as video_id,
    s.start_key::text                as start_key,
    s.sent_text_sha256::text         as sent_text_sha256,
    s.topic_slug::text               as topic_slug,
    s.question_version::text         as question_version,
    s.model::text                    as model,
    s.unit_kind::text                as unit_kind,
    nullif(s.who, '')::text          as who,
    s.who_p::numeric(6, 4)           as who_p,
    nullif(s.side, '')::text         as side,
    s.side_p::numeric(6, 4)          as side_p,
    s.asks_question_p::numeric(6, 4) as asks_question_p,
    s.on_topic_p::numeric(6, 4)      as on_topic_p,
    s.input_tokens::integer          as input_tokens,
    s.screened_at                    as screened_at
from src as s
inner join current_version as c
    on c.topic_slug = s.topic_slug and c.question_version = s.question_version
order by s.topic_slug, s.video_id, s.start_key, s.sent_text_sha256, s.screened_at desc

{% else %}

select
    cast(null as text)           as video_id,
    cast(null as text)           as start_key,
    cast(null as text)           as sent_text_sha256,
    cast(null as text)           as topic_slug,
    cast(null as text)           as question_version,
    cast(null as text)           as model,
    cast(null as text)           as unit_kind,
    cast(null as text)           as who,
    cast(null as numeric(6, 4))  as who_p,
    cast(null as text)           as side,
    cast(null as numeric(6, 4))  as side_p,
    cast(null as numeric(6, 4))  as asks_question_p,
    cast(null as numeric(6, 4))  as on_topic_p,
    cast(null as integer)        as input_tokens,
    cast(null as timestamptz)    as screened_at
where false

{% endif %}
