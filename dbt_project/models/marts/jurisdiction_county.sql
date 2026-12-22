{{ config(
    materialized='table',
    tags=['marts', 'jurisdictions', 'api'],
    contract={'enforced': true}
) }}

/*
    jurisdiction_county (#1323): one primary county for each local government, so a data-center
    story can speak for a county. Grain: one row per jurisdiction_id.

    - county government: its own 5-digit geoid
    - city, town, school district: the place_county row with the largest land_share
      (ties break on county_jurisdiction_id)
    PK jurisdiction_id; FK to jurisdictions.
*/

with county_gov as (
    select
        jurisdiction_id::text as jurisdiction_id,
        left(geoid::text, 5) as county_geoid,
        name::text as county,
        state_code::text as state_code
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
      and geoid is not null
      and length(geoid::text) >= 5
),

place_primary as (
    select
        pc.jurisdiction_id::text as jurisdiction_id,
        left(c.geoid::text, 5) as county_geoid,
        c.name::text as county,
        j.state_code::text as state_code,
        row_number() over (
            partition by pc.jurisdiction_id
            order by pc.land_share desc nulls last, pc.county_jurisdiction_id
        ) as rn
    from {{ ref('place_county') }} as pc
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = pc.jurisdiction_id
    inner join {{ ref('jurisdictions') }} as c on c.jurisdiction_id = pc.county_jurisdiction_id
    where c.geoid is not null
)

select jurisdiction_id, county_geoid, county, state_code
from county_gov
union all
select jurisdiction_id, county_geoid, county, state_code
from place_primary
where rn = 1
