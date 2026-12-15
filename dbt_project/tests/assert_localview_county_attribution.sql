{{ config(severity='error', tags=['localview', 'jurisdictions']) }}

/*
#3232: a LocalView meeting typed `county` whose st_fips is a county GEOID we hold must resolve to that county, never
to a same-named city (Jackson County, AL came out as the city of Jackson, 9,729 county-typed meetings matched as a
municipality on 2026-12-11).

#3337: a LocalView meeting typed `county` with a 7-digit place code in st_fips whose (state_code, jurisdiction_name)
is listed in `localview_county_override` must resolve to that seed row's county GEOID. Unlisted 7-digit places keep
the place match (towns where LocalView's county label is wrong, or mixed-jurisdiction places).

Output: one row per wrongly attributed meeting.
*/

with expected_5digit as (
    select
        e.event_id,
        e.jurisdiction_name,
        e.state_code,
        e.st_fips,
        j.jurisdiction_id as expected_jurisdiction_id
    from {{ source('bronze', 'bronze_events_localview') }} as e
    inner join {{ ref('int_jurisdictions') }} as j
        on j.geoid = e.st_fips
       and j.state_code = e.state_code
       and j.jurisdiction_type = 'county'
    where e.jurisdiction_type = 'county'
      and length(e.st_fips) = 5
),

expected_override as (
    select
        e.event_id,
        e.jurisdiction_name,
        e.state_code,
        e.st_fips,
        j.jurisdiction_id as expected_jurisdiction_id
    from {{ source('bronze', 'bronze_events_localview') }} as e
    inner join {{ ref('localview_county_override') }} as ov
        on ov.state_code = e.state_code
       and ov.jurisdiction_name = e.jurisdiction_name
    inner join {{ ref('int_jurisdictions') }} as j
        on j.geoid = ov.county_geoid
       and j.jurisdiction_type = 'county'
    where e.jurisdiction_type = 'county'
      and length(e.st_fips) = 7
),

expected as (
    select * from expected_5digit
    union all
    select * from expected_override
)

select
    l.event_id,
    l.jurisdiction_name,
    l.state_code,
    ex.st_fips,
    l.jurisdiction_id,
    ex.expected_jurisdiction_id,
    l.jurisdiction_match_type
from {{ ref('int_events_localview') }} as l
inner join expected as ex on ex.event_id = l.event_id
where l.jurisdiction_id is distinct from ex.expected_jurisdiction_id
   or l.jurisdiction_match_type is distinct from 'county'
