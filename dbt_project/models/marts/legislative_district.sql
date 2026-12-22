{{ config(
    materialized='table',
    indexes=[{'columns': ['state_code', 'layer'], 'type': 'btree'}]
) }}

/*
    public.legislative_district — every state senate, state house and congressional district (#4404).
    Grain: one row per layer and district, newest Census vintage.

    Source: U.S. Census Bureau cartographic boundary files (cb_<year>_us_sldu|sldl|cd119_500k, public domain), in
    bronze_census_boundary. The polygons stay in bronze: a reader's district is found by the Census Geocoder from the
    point their device gives (POST /api/legislative-districts), whose GEOIDs are this table's geoid. The point is used
    once and never stored.

    PK : legislative_district_id = '<layer>:<geoid>'   (for example 'sldu:01021', 'cd:0107')
*/

with b as (
    select * from {{ ref('stg_census_boundary') }}
    where layer in ('sldu', 'sldl', 'cd')
),

states as (
    select state_fips, name as state from {{ ref('stg_census_boundary') }} where layer = 'state'
)

select
    (b.layer || ':' || b.geoid)::text                                   as legislative_district_id,
    b.layer::text                                                       as layer,
    b.geoid::text                                                       as geoid,
    b.state_code::text                                                  as state_code,
    s.state::text                                                       as state,
    b.name::text                                                        as district_name,
    -- The Census's own words: 'State Senate District 21', 'Congressional District 7', 'Chittenden-16 State House District'.
    coalesce(b.name_lsad, b.name, b.geoid)::text                        as district_label,
    b.vintage::integer                                                  as vintage
from b
left join states as s on s.state_fips = b.state_fips
where b.state_code is not null
