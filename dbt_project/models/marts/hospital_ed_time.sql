{{ config(materialized='table', tags=['marts', 'hospital_ed_time']) }}

/*
    hospital_ed_time (#3136): how long a hospital's emergency department visits typically take, from CMS Care
    Compare's Timely and Effective Care measures. One row per hospital x measure x period
    (PK ccn, measure_id, period_end).

    - OP_18b: the median minutes patients spent in the emergency department before going home, over a past 12-month
      period. OP_18c: the same for psychiatric/mental health patients.
    - It is NOT a live or current wait time. Every row carries its period, and the site shows it with the period and
      the 911 note (web_docs/docs/development/health-wait-times-sources.md).
    - Only reported figures: a row whose minutes CMS didn't report ("Not Available") is left out, so a hospital
      without a figure shows nothing, never 0.
    - ccn will reference the hospital mart (#2623) once it exists; until then the Care Locations layer matches it to
      its points by name and address.
*/

with t as (
    select *
    from {{ ref('stg_cms__timely_care') }}
    where minutes is not null
      and minutes >= 0
      and measure_id in ('OP_18b', 'OP_18c')
),

states as (
    select state_code, max(name) as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
    group by state_code
)

select
    t.ccn::text                     as ccn,
    t.measure_id::text              as measure_id,
    t.period_end::date              as period_end,
    t.period_start::date            as period_start,
    t.hospital_name::text           as hospital_name,
    t.address::text                 as address,
    t.city::text                    as city,
    t.state_code::varchar(2)        as state_code,
    s.state::text                   as state,
    t.zip_code::text                as zip_code,
    t.minutes::integer              as minutes,
    t.sample::integer               as sample,
    t.footnote::text                as footnote,
    t.dataset_id::text              as dataset_id,
    t.source_url::text              as source_url,
    t.fetched_at::timestamptz       as fetched_at
from t
left join states s on s.state_code = t.state_code
