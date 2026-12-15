{{ config(materialized='table', tags=['survey', 'serving']) }}

/*
    One row per survey measure the topic maps can shade (#3112). Curated metadata from the survey_measure_seed seed;
    the period and fetch time come from the loaded rows, never typed in. Decision record:
    web_docs/docs/development/topic-map-survey-layer.md.
*/

with places as (
    select measure_id as source_table,
           make_date(min(data_year), 1, 1) as period_start,
           make_date(max(data_year), 12, 31) as period_end,
           max(fetched_at) as fetched_at
    from {{ ref('stg_cdc_places_county') }}
    where value_pct is not null
    group by measure_id
),

pulse as (
    select table_id as source_table,
           min(period_start) as period_start,
           max(period_end) as period_end,
           max(fetched_at) as fetched_at
    from {{ ref('stg_census_pulse_state') }}
    where estimate is not null
    group by table_id
),

-- #3444: state opinion polls, over each state's latest poll for the measure (the polls the map shows)
latest_poll as (
    select distinct on (measure_id, state_code) measure_id, field_start, field_end, read_on
    from {{ ref('state_opinion_poll') }}
    order by measure_id, state_code, field_end desc, poll_id
),

polls as (
    select measure_id as source_table,
           min(field_start) as period_start,
           max(field_end) as period_end,
           max(read_on)::timestamp as fetched_at
    from latest_poll
    group by measure_id
),

periods as (
    select 'cdc_places' as source_system, * from places
    union all
    select 'census_pulse' as source_system, * from pulse
    union all
    select 'state_polls' as source_system, * from polls
)

select
    s.measure_id::text          as measure_id,
    s.topic_key::text           as topic_key,
    s.kind::text                as kind,
    s.publisher::text           as publisher,
    s.survey_name::text         as survey_name,
    s.measure_label::text       as measure_label,
    s.definition::text          as definition,
    s.population::text          as population,
    s.unit::text                as unit,
    s.higher_means::text        as higher_means,
    s.is_modelled::boolean      as is_modelled,
    s.area_level::text          as area_level,
    p.period_start::date        as period_start,
    p.period_end::date          as period_end,
    s.source_url::text          as source_url,
    s.citation_text::text       as citation_text,
    p.fetched_at::timestamp     as fetched_at
from {{ ref('survey_measure_seed') }} as s
join periods as p
  on p.source_system = s.source_system and p.source_table = s.source_table
