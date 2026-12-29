{{ config(
    materialized='table',
    post_hook=[
        "create index if not exists ix_county_health_care_access_state on {{ this }} (state_code)",
        "create index if not exists ix_county_health_care_access_jurisdiction on {{ this }} (county_jurisdiction_id)",
    ],
) }}
/*
    County health care access index (#2549). Grain: one row per county (county_fips), every county in
    the jurisdictions mart.

    Counts per county (a facility is counted in the county its source places it in):
      hospitals                 HIFLD open hospitals (stg_hifld__hospital)
      health_centers            HRSA FQHC and look-alike sites (stg_hrsa__health_center_site)
      dentists                  active CMS NPPES providers with a 1223* taxonomy, by practice ZIP's county
      mental_health_facilities  SAMHSA FindTreatment.gov listings of type MH
      addiction_facilities      SAMHSA FindTreatment.gov listings of type SA or OTP
    Rate per 100,000 = count / ACS population * 100000 (population from the jurisdictions mart, ACS).

    health_care_access_index = mean of the available measures' percentile ranks (0-100) among counties
    with a rate for that measure. A source with no rows at all makes that measure NULL for every county
    (unavailable), never 0, and it leaves the index; a county with no population has no rates.
    measures_available says how many of the five went into the index. sources_as_of = the oldest of
    the sources' newest fetch dates.
*/
with county as (
    select
        j.jurisdiction_id                  as county_jurisdiction_id,
        j.geoid::char(5)                   as county_fips,
        j.state_code,
        j.state_name                       as state,
        j.county_name,
        nullif(j.population, 0)::integer   as population
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type = 'county'
      and length(j.geoid) = 5
),

hospital as (
    select county_fips, count(*) as n, max(fetched_date) as fetched
    from {{ ref('stg_hifld__hospital') }} where county_fips is not null group by 1
),
health_center as (
    select county_fips, count(*) as n
    from {{ ref('stg_hrsa__health_center_site') }} where county_fips ~ '^[0-9]{5}$' group by 1
),
dentist as (
    select county_fips, count(*) as n
    from {{ ref('stg_nppes__dentist') }} where county_fips is not null group by 1
),
samhsa as (
    select county_fips,
        count(distinct facility_key) filter (where care_type = 'mental_health') as mh,
        count(distinct facility_key) filter (where care_type = 'addiction')     as sa
    from {{ ref('stg_samhsa__treatment_facility') }} where county_fips is not null group by 1
),

loaded as (
    select
        (select count(*) from {{ ref('stg_hifld__hospital') }})          as hospital_rows,
        (select count(*) from {{ ref('stg_hrsa__health_center_site') }}) as health_center_rows,
        (select count(*) from {{ ref('stg_nppes__dentist') }})           as dentist_rows,
        (select count(*) from {{ ref('stg_samhsa__treatment_facility') }}) as samhsa_rows,
        (select max(fetched_date) from {{ ref('stg_hifld__hospital') }})  as hospital_as_of,
        (select max(last_seen_at)::date from {{ source('bronze', 'bronze_hrsa_health_center_site') }}) as health_center_as_of,
        (select max(fetched_date) from {{ ref('stg_nppes__dentist') }})   as dentist_as_of,
        (select max(fetched_date) from {{ ref('stg_samhsa__treatment_facility') }}) as samhsa_as_of
),

counts as (
    select
        c.*,
        case when l.hospital_rows > 0 then coalesce(h.n, 0) end        as hospitals,
        case when l.health_center_rows > 0 then coalesce(hc.n, 0) end  as health_centers,
        case when l.dentist_rows > 0 then coalesce(d.n, 0) end         as dentists,
        case when l.samhsa_rows > 0 then coalesce(s.mh, 0) end         as mental_health_facilities,
        case when l.samhsa_rows > 0 then coalesce(s.sa, 0) end         as addiction_facilities,
        (select least(hospital_as_of, health_center_as_of, dentist_as_of, samhsa_as_of) from loaded) as sources_as_of
    from county as c
    cross join loaded as l
    left join hospital as h using (county_fips)
    left join health_center as hc using (county_fips)
    left join dentist as d using (county_fips)
    left join samhsa as s using (county_fips)
),

rates as (
    select
        *,
        round(hospitals * 100000.0 / population, 2)                as hospitals_per_100k,
        round(health_centers * 100000.0 / population, 2)           as health_centers_per_100k,
        round(dentists * 100000.0 / population, 2)                 as dentists_per_100k,
        round(mental_health_facilities * 100000.0 / population, 2) as mental_health_facilities_per_100k,
        round(addiction_facilities * 100000.0 / population, 2)     as addiction_facilities_per_100k
    from counts
),

ranked as (
    select
        *,
        percent_rank() over (order by hospitals_per_100k)                as p_hospitals,
        percent_rank() over (order by health_centers_per_100k)           as p_health_centers,
        percent_rank() over (order by dentists_per_100k)                 as p_dentists,
        percent_rank() over (order by mental_health_facilities_per_100k) as p_mental_health,
        percent_rank() over (order by addiction_facilities_per_100k)     as p_addiction
    from rates
)

select
    county_fips,
    county_jurisdiction_id,
    state_code,
    state,
    county_name,
    population,
    hospitals,
    health_centers,
    dentists,
    mental_health_facilities,
    addiction_facilities,
    hospitals_per_100k,
    health_centers_per_100k,
    dentists_per_100k,
    mental_health_facilities_per_100k,
    addiction_facilities_per_100k,
    (
        (p_hospitals is not null)::int + (p_health_centers is not null)::int + (p_dentists is not null)::int
        + (p_mental_health is not null)::int + (p_addiction is not null)::int
    )::integer                                                        as measures_available,
    case when coalesce(p_hospitals, p_health_centers, p_dentists, p_mental_health, p_addiction) is not null then
        round((
            (coalesce(p_hospitals, 0) + coalesce(p_health_centers, 0) + coalesce(p_dentists, 0)
             + coalesce(p_mental_health, 0) + coalesce(p_addiction, 0)) * 100.0
            / nullif((p_hospitals is not null)::int + (p_health_centers is not null)::int + (p_dentists is not null)::int
                     + (p_mental_health is not null)::int + (p_addiction is not null)::int, 0)
        )::numeric, 1)
    end                                                               as health_care_access_index,
    sources_as_of
from ranked
