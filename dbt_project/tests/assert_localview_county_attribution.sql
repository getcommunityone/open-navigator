{{ config(severity='error', tags=['localview', 'jurisdictions']) }}

/*
#3232: a LocalView meeting typed `county` whose st_fips is a county GEOID we hold must resolve to that county, never
to a same-named city (Jackson County, AL came out as the city of Jackson, 9,729 county-typed meetings matched as a
municipality on 2026-12-11).

County-typed meetings with a 7-digit place code in st_fips are not checked: LocalView's own code names the town there,
so they keep the place match (see int_events_localview).

Output: one row per wrongly attributed meeting.
*/

select
    l.event_id,
    l.jurisdiction_name,
    l.state_code,
    e.st_fips,
    l.jurisdiction_id,
    l.jurisdiction_match_type
from {{ ref('int_events_localview') }} as l
inner join {{ source('bronze', 'bronze_events_localview') }} as e on e.event_id = l.event_id
inner join {{ ref('int_jurisdictions') }} as j
    on j.geoid = e.st_fips
   and j.state_code = e.state_code
   and j.jurisdiction_type = 'county'
where e.jurisdiction_type = 'county'
  and length(e.st_fips) = 5
  and (l.jurisdiction_id is distinct from j.jurisdiction_id or l.jurisdiction_match_type is distinct from 'county')
