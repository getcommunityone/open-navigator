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
    - ccn will reference the hospital mart (#2623) once it exists. Until then care_location_id links the row to the
      Care Locations layer's hospital point (#3128): same state and 5-digit ZIP, and the same normalized street
      address or the same normalized name, with exactly one point matching. Otherwise it is null, never guessed.
*/

with t as (
    select *
    from {{ ref('stg_cms__timely_care') }}
    where minutes is not null
      and minutes >= 0
      and measure_id in ('OP_18b', 'OP_18c')
),

hospital_point as (
    select
        care_location_id,
        state_code,
        left(regexp_replace(coalesce(zip, ''), '\D', '', 'g'), 5)   as zip5,
        {{ normalize_address('address') }}                           as address_key,
        {{ normalize_org_name('name') }}                             as name_key
    from {{ ref('care_location') }}
    where kind = 'hospital'
),

point_match as (
    select ccn, measure_id, period_end, care_location_id
    from (
        select
            t.ccn, t.measure_id, t.period_end, p.care_location_id,
            count(*) over (partition by t.ccn, t.measure_id, t.period_end) as n_points
        from t
        inner join hospital_point p
            on p.state_code = t.state_code
           and p.zip5 = left(regexp_replace(coalesce(t.zip_code, ''), '\D', '', 'g'), 5)
           and (
               (p.address_key is not null and p.address_key = {{ normalize_address('t.address') }})
               or (p.name_key is not null and p.name_key = {{ normalize_org_name('t.hospital_name') }})
           )
    ) m
    where n_points = 1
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
    t.fetched_at::timestamptz       as fetched_at,
    pm.care_location_id::text       as care_location_id
from t
left join states s on s.state_code = t.state_code
left join point_match pm
    on pm.ccn = t.ccn and pm.measure_id = t.measure_id and pm.period_end = t.period_end
