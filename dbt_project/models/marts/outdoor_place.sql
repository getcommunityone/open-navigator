{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'places'], contract={'enforced': true},
    indexes=[
        {'columns': ['block_group_geoid']},
        {'columns': ['tract_geoid']},
        {'columns': ['zip', 'kind']},
        {'columns': ['jurisdiction_id', 'kind']},
        {'columns': ['town_jurisdiction_id', 'kind']},
        {'columns': ['county_jurisdiction_id', 'kind']},
        {'columns': ['longitude', 'latitude']},
    ],
) }}

/*
    public.outdoor_place: parks, playgrounds, bike paths and lanes, bike racks, parking, bus stops, car chargers and sports fields, for My block (#5847, #5848).
    GRAIN: one row per mapped feature and kind inside a U.S. block group. PK: outdoor_place_id. FK: jurisdiction_id,
    county_jurisdiction_id -> jurisdictions.

    Placed by its middle point on the Census block groups, so a long path counts once, where its middle is. The tract, county and
    state come from the block group's code; the ZIP is the tract's main one (census_tract_zip), as for the clips of Reels.
    jurisdiction_id is the city the point is in, else the county; town_jurisdiction_id is the county subdivision (a New England
    town, a township), as in nearby_place. A place with no U.S. block group is left out.

    Mapped by volunteers: a count is what is mapped, not what exists. parking_spaces is null unless the map records it.
*/

with county_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'county' group by geoid
),

place_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'city' group by geoid
),

town_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'town' group by geoid
)

select
    p.outdoor_place_id::text                                as outdoor_place_id,
    p.kind::text                                            as kind,
    p.name::text                                            as name,
    p.latitude::double precision                            as latitude,
    p.longitude::double precision                           as longitude,
    p.parking_spaces::integer                               as parking_spaces,
    p.accessible_spaces::integer                            as accessible_spaces,
    p.bike_spaces::integer                                  as bike_spaces,
    p.sport::text                                           as sport,
    p.parking_type::text                                    as parking_type,
    p.access::text                                          as access,
    p.has_fee::boolean                                      as has_fee,
    p.area_sq_m::double precision                           as area_sq_m,
    p.length_m::double precision                            as length_m,
    st_asgeojson(st_geomfromtext(p.line_wkt, 4326), 5)::text as line_geojson,
    g.block_group_geoid::text                                           as block_group_geoid,
    left(g.block_group_geoid, 11)::text                                 as tract_geoid,
    z.zip::text                                             as zip,
    g.state_code::text                                      as state_code,
    {{ state_code_to_name('g.state_code') }}::text          as state,
    cj.jurisdiction_id::text                                as county_jurisdiction_id,
    tj.jurisdiction_id::text                                as town_jurisdiction_id,
    coalesce(pj.jurisdiction_id, cj.jurisdiction_id)::text  as jurisdiction_id,
    p.source_url::text                                      as source_url,
    '© OpenStreetMap contributors, Overture Maps Foundation'::text as attribution,
    p.loaded_at::timestamptz                                as loaded_at
from {{ ref('stg_overture__outdoor_place') }} as p
join {{ ref('int_map_point_area') }} as g on g.record_id = p.outdoor_place_id
left join county_j as cj on cj.geoid = left(g.block_group_geoid, 5)
left join place_j as pj on pj.geoid = g.place_geoid
left join town_j as tj on tj.geoid = g.town_geoid
left join {{ ref('census_tract_zip') }} as z on z.tract_geoid = left(g.block_group_geoid, 11)
