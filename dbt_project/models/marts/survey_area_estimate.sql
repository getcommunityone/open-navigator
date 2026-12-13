{{ config(materialized='table', tags=['survey', 'serving'],
          indexes=[{'columns': ['measure_id', 'state_code']}]) }}

/*
    One row per survey measure x area (#3112): a state or county's published figure for the measure, matched to its
    jurisdictions row on the FIPS code (state 2 digits, county 5 digits). Areas the source publishes that match no
    jurisdiction (the PLACES national row, suppressed estimates) are not served.

    CDC PLACES: the published crude prevalence and 95% confidence interval; sample_size is null (a modelled estimate).
    Household Pulse: a share computed from the published counts of adults, 100 * numerator / (yes + no), "Did not
    report" left out. The tables publish a standard error for each count but not for the share (it needs the
    covariance), so the interval is null rather than guessed. sample_size is the state's Cycle 9 respondent count
    (all questions), not the number who answered this one.
*/

with places as (
    select 'cdc-places-2025-access2'::text as measure_id,
           'county'::text as area_level,
           fips_code, value_pct, ci_low, ci_high, null::integer as sample_size, {{ survey_poll_nulls() }}
    from {{ ref('stg_cdc_places_county') }}
    where measure_id = 'ACCESS2' and data_value_type_id = 'CrdPrv' and value_pct is not null
),

pulse_cells as (
    select table_id, area_label, column_key, estimate
    from {{ ref('stg_census_pulse_state') }}
    where table_id in ('employ1', 'housing1b')
),

pulse_share as (
    select 'census-hps-2024c09-income-loss'::text as measure_id, area_label,
           100.0 * max(estimate) filter (where column_key = 'yes')
           / nullif(max(estimate) filter (where column_key = 'yes') + max(estimate) filter (where column_key = 'no'), 0) as value_pct
    from pulse_cells where table_id = 'employ1' group by area_label
    union all
    select 'census-hps-2024c09-behind-on-rent'::text, area_label,
           100.0 * max(estimate) filter (where column_key = 'no')
           / nullif(max(estimate) filter (where column_key = 'yes') + max(estimate) filter (where column_key = 'no'), 0)
    from pulse_cells where table_id = 'housing1b' group by area_label
),

states as (
    select jurisdiction_id, fips_code, state_code, state_name
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'state'
),

respondents as (
    select st.state_code, q.estimate::integer as n
    from {{ ref('stg_census_pulse_state') }} as q
    join states as st on st.state_name = q.area_label
    where q.table_id = 'quality_a1' and q.column_key = 'number_of_respondents'
),

pulse as (
    select ps.measure_id, 'state'::text as area_level, st.fips_code, ps.value_pct,
           null::numeric as ci_low, null::numeric as ci_high, r.n as sample_size, {{ survey_poll_nulls() }}
    from pulse_share as ps
    join states as st on st.state_code = ps.area_label
    left join respondents as r on r.state_code = st.state_code
    where ps.value_pct is not null
),

-- #3444: each state's latest poll for an opinion measure; value_pct is the share opposed, as the pollster published it.
-- The poll's own wording, pollster, dates and population travel with the row, because the wording differs by state.
latest_poll as (
    select distinct on (measure_id, state_code) *
    from {{ ref('state_opinion_poll') }}
    order by measure_id, state_code, field_end desc, poll_id
),

polls as (
    select lp.measure_id, 'state'::text as area_level, st.fips_code, lp.oppose_pct as value_pct,
           null::numeric as ci_low, null::numeric as ci_high, lp.sample_size,
           lp.pollster, lp.question_text, lp.population, lp.field_start, lp.field_end,
           lp.favor_label, lp.favor_pct, lp.unsure_pct, lp.source_url as poll_url
    from latest_poll as lp
    join states as st on st.state_code = lp.state_code
),

estimates as (
    select * from places
    union all
    select * from pulse
    union all
    select * from polls
)

select
    e.measure_id::text                       as measure_id,
    j.jurisdiction_id::text                  as jurisdiction_id,
    j.fips_code::text                        as fips_code,
    j.state_code::text                       as state_code,
    coalesce(s.state_name, j.state_name)::text as state,
    (case when e.area_level = 'county' then j.county_name end)::text as county_name,
    round(e.value_pct, 2)::numeric(5, 2)     as value_pct,
    round(e.ci_low, 2)::numeric(5, 2)        as ci_low,
    round(e.ci_high, 2)::numeric(5, 2)       as ci_high,
    e.sample_size::integer                   as sample_size,
    e.pollster::text                         as pollster,
    e.question_text::text                    as question_text,
    e.population::text                       as population,
    e.field_start::date                      as field_start,
    e.field_end::date                        as field_end,
    e.favor_label::text                      as favor_label,
    round(e.favor_pct, 2)::numeric(5, 2)     as favor_pct,
    round(e.unsure_pct, 2)::numeric(5, 2)    as unsure_pct,
    e.poll_url::text                         as poll_url
from estimates as e
join {{ ref('jurisdictions') }} as j
  on j.jurisdiction_type = e.area_level and j.fips_code = e.fips_code
left join states as s on s.state_code = j.state_code
