{{ config(materialized='view') }}

/*
    Staging (#1794, epic #1788): Jev's v4 reading of one proposition in one item episode of a meeting, typed. One row
    per (video_id, episode_no, proposition_slug, question_version, axis). Jev is a classifier: probabilities only, no
    text, never tied to a person.

    is_current_question_version: per proposition, the version with the most meetings read, newest on a tie (#2111).
    Not hardcoded, so a reworded proposition takes over once its re-read covers as many meetings as the old one; a
    sample under new wording can't shrink the maps. Versions asked differently aren't mixed.

    label_p is the probability of the chosen label.

    The bronze columns are the ones llm.typesafe.proposition_store.CREATE_SQL creates (a test keeps them in step).
    Builds as an empty, typed relation until the v4 screener creates the bronze table, so dbt runs keep passing: an
    honest "not read yet".
*/

{%- set bronze = source('bronze', 'bronze_transcript_proposition_jev') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

with src as (
    select * from {{ bronze }}
),

current_version as (
    select distinct on (proposition_slug) proposition_slug, question_version
    from (
        select proposition_slug, question_version,
               count(distinct video_id) as meetings_read,
               max(screened_at)         as last_screened_at
        from src
        group by proposition_slug, question_version
    ) as v
    -- Most meetings read wins, newest on a tie (#2111): a sample under new wording must not replace a full read.
    order by proposition_slug, meetings_read desc, last_screened_at desc
)

select
    s.video_id::text                                                  as video_id,
    s.episode_no::integer                                             as episode_no,
    s.proposition_slug::text                                          as proposition_slug,
    s.question_version::text                                          as question_version,
    s.axis::text                                                      as axis,
    s.topic_id::integer                                               as topic_id,
    s.label::text                                                     as label,
    s.probabilities                                                   as probabilities,
    (s.probabilities ->> s.label)::numeric                            as label_p,
    nullif(s.regime, '')::text                                        as regime,
    s.coverage_ok::boolean                                            as coverage_ok,
    nullif(s.decision_id, '')::text                                   as decision_id,
    s.model::text                                                     as model,
    s.screened_at                                                     as screened_at,
    (c.question_version is not null)                                  as is_current_question_version
from src as s
left join current_version as c
    on c.proposition_slug = s.proposition_slug and c.question_version = s.question_version

{% else %}

select
    cast(null as text)        as video_id,
    cast(null as integer)     as episode_no,
    cast(null as text)        as proposition_slug,
    cast(null as text)        as question_version,
    cast(null as text)        as axis,
    cast(null as integer)     as topic_id,
    cast(null as text)        as label,
    cast(null as jsonb)       as probabilities,
    cast(null as numeric)     as label_p,
    cast(null as text)        as regime,
    cast(null as boolean)     as coverage_ok,
    cast(null as text)        as decision_id,
    cast(null as text)        as model,
    cast(null as timestamptz) as screened_at,
    cast(null as boolean)     as is_current_question_version
where false

{% endif %}
