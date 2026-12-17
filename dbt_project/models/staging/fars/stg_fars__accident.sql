/*
    Staging: deadly road crashes from NHTSA's Fatality Analysis Reporting System (#4022).
    Source: https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars, via ingestion.fars.load.
    Public U.S. government data. Grain: one row per crash (crash_year, st_case) in each year's newest load: NHTSA
    reissues a year's file when it is made final and can leave a case out of it.

    Only where, when and how many died. The crash-level record holds no age, sex, race or test result, and the hour,
    the day and the hospital times it does hold are left in bronze on purpose: with the place they would point to one
    person. Unknown values in the source (88 and 99 codes, 77.7777 coordinates, "Not Reported") are null.
*/

with src as (
    select * from {{ source('bronze', 'bronze_fars_accident') }}
),

newest as (
    select crash_year, max(loaded_at) as loaded_at from src group by crash_year
),

typed as (
    select
        s.crash_year,
        s.st_case::integer                                                           as st_case,
        s.is_final,
        nullif(btrim(s.record ->> 'STATE'), '')::integer                             as state_fips_n,
        nullif(btrim(s.record ->> 'COUNTY'), '')::integer                            as county_fips_n,
        nullif(btrim(s.record ->> 'MONTH'), '')::integer                             as month_n,
        nullif(btrim(s.record ->> 'FATALS'), '')::integer                            as deaths,
        nullif(btrim(s.record ->> 'PEDS'), '')::integer                              as people_outside_vehicles,
        btrim(s.record ->> 'CITYNAME')                                               as city_raw,
        btrim(regexp_replace(s.record ->> 'TWAY_ID', '\s+', ' ', 'g'))               as road_raw,
        case when btrim(s.record ->> 'LATITUDE') ~ '^-?[0-9]+(\.[0-9]+)?$'
            then (s.record ->> 'LATITUDE')::double precision end                     as lat,
        case when btrim(s.record ->> 'LONGITUD') ~ '^-?[0-9]+(\.[0-9]+)?$'
            then (s.record ->> 'LONGITUD')::double precision end                     as lon,
        s.source_url,
        s.loaded_at
    from src as s
    inner join newest as n on n.crash_year = s.crash_year and n.loaded_at = s.loaded_at
)

select
    crash_year,
    st_case,
    is_final,
    lpad(state_fips_n::text, 2, '0')                                                 as state_fips,
    -- 0 = not applicable; 997 to 999 = other, not reported, unknown
    case when county_fips_n between 1 and 996
        then lpad(state_fips_n::text, 2, '0') || lpad(county_fips_n::text, 3, '0') end as county_geoid,
    case when month_n between 1 and 12 then month_n end                              as crash_month,
    deaths,
    people_outside_vehicles,
    case when city_raw !~* '^(not applicable|not reported|reported as unknown|unknown|other|)$'
        then city_raw end                                                            as city_name,
    case when road_raw !~* '^(not reported|reported as unknown|unknown|)$'
        then road_raw end                                                            as road_name,
    -- The 50 states and DC. 77.7777, 88.8888 and 99.9999 are the source's codes for a point it doesn't have.
    case when lat between 18 and 72 and lon between -180 and -65 then lat end        as latitude,
    case when lat between 18 and 72 and lon between -180 and -65 then lon end        as longitude,
    source_url,
    loaded_at
from typed
