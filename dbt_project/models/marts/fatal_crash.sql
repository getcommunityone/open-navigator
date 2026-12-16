{#- Indexes use dbt's indexes config (named per build), see dbt-index-rule.md (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['state_code'], 'type': 'btree'},
        {'columns': ['longitude', 'latitude'], 'type': 'btree'},
    ]
) }}

/*
    public.fatal_crash — deadly road crashes with a location, for the Traffic safety map's "Deadly crashes" layer (#4022).
    Grain: one row per crash. Source: NHTSA's Fatality Analysis Reporting System (FARS), every crash on a public road in
    the 50 states and DC in which someone died.

    PRIVACY (AGENTS.md): where, month and year, and how many died. Nothing about who: no age, sex, race, test result,
    injury, day or hour is served, and a crash is never joined to a news story or an obituary.

    Placed in a county by point-in-polygon on the Census county boundaries, as care_location is. Left out:
      * a crash with no coordinates (it can't be drawn);
      * a crash whose point falls inside another state than the one reporting it (a wrong point).
    A point in no county polygon (a bridge, the shoreline) is kept with the county the source gives.

    PK : fatal_crash_id = '<crash_year>-<st_case>'
    FK : county_jurisdiction_id -> jurisdictions
*/

with crash as (
    select
        c.crash_year::text || '-' || c.st_case::text            as fatal_crash_id,
        c.*,
        ST_SetSRID(ST_MakePoint(c.longitude, c.latitude), 4326) as geom_pt
    from {{ ref('stg_fars__accident') }} as c
    where c.latitude is not null and c.longitude is not null
),

in_county as (
    select distinct on (c.fatal_crash_id)
        c.fatal_crash_id, b.geoid
    from crash as c
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, c.geom_pt)
    -- a point on a shared county line goes to the county the source names
    order by c.fatal_crash_id, (b.geoid = c.county_geoid) desc nulls last, b.geoid
),

county_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id, min(name) as name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
    group by geoid
),

state_code as (
    select distinct state_fips, upper(state_code) as state_code
    from {{ ref('stg_census_boundary') }}
    where layer = 'state' and state_code is not null
),

newest as (
    select max(crash_year) as crash_year from {{ ref('stg_fars__accident') }}
)

select
    c.fatal_crash_id::text                                  as fatal_crash_id,
    c.crash_year::integer                                   as crash_year,
    c.crash_month::integer                                  as crash_month,
    c.deaths::integer                                       as deaths,
    (c.people_outside_vehicles > 0)::boolean                as involved_nonmotorist,
    c.road_name::text                                       as road_name,
    c.latitude::double precision                            as latitude,
    c.longitude::double precision                           as longitude,
    c.city_name::text                                       as city_name,
    cj.name::text                                           as county_name,
    cj.jurisdiction_id::text                                as county_jurisdiction_id,
    s.state_code::text                                      as state_code,
    {{ state_code_to_name('s.state_code') }}::text          as state,
    -- NHTSA's newest year is its annual report file, which can still change; every earlier year is final.
    (c.crash_year < n.crash_year)::boolean                  as is_final,
    c.source_url::text                                      as source_url,
    c.last_seen_at::timestamptz                             as loaded_at
from crash as c
cross join newest as n
inner join state_code as s on s.state_fips = c.state_fips
left join in_county as ic on ic.fatal_crash_id = c.fatal_crash_id
left join county_j as cj on cj.geoid = coalesce(ic.geoid, c.county_geoid)
where ic.geoid is null or left(ic.geoid, 2) = c.state_fips
