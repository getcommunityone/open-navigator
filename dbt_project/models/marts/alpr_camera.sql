{{ config(
    materialized='table',
    post_hook=[
        "create index if not exists ix_alpr_camera_state on {{ this }} (state_code)",
        "create index if not exists ix_alpr_camera_county on {{ this }} (county_jurisdiction_id)",
        "create index if not exists ix_alpr_camera_jurisdiction on {{ this }} (jurisdiction_id)",
    ],
) }}
/*
    License plate reader (ALPR) cameras placed in their state, county and city (#2229).
    Grain: one row per camera (OSM element) inside a U.S. state or territory boundary.

    Source: DeFlock (https://deflock.org/), OpenStreetMap-derived, ODbL. Every row carries
    attribution and osm_url so the map can credit "© OpenStreetMap contributors · DeFlock"
    and link each camera to its source record.

    Placement is point-in-polygon (PostGIS ST_Intersects) against the Census 1:500k
    boundaries (stg_census_boundary). county_jurisdiction_id / place_jurisdiction_id are our
    jurisdictions with the same GEOID (county: 5 digits; city: the 7-digit place GEOID).
    jurisdiction_id is the city when the camera is inside one, else the county. A point on a
    shared border takes the lowest GEOID, so each camera has one row. Cameras outside every
    state polygon (offshore or outside the U.S.) are left out.
*/

with cam as (
    select
        *,
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) as pt
    from {{ ref('stg_deflock_alpr_camera') }}
),

boundary as (
    select layer, geoid, name, name_lsad, state_code, geom from {{ ref('stg_census_boundary') }}
),

in_state as (
    select distinct on (c.camera_id) c.camera_id, b.state_code
    from cam as c
    inner join boundary as b on b.layer = 'state' and ST_Intersects(b.geom, c.pt)
    order by c.camera_id, b.geoid
),

in_county as (
    select distinct on (c.camera_id) c.camera_id, b.geoid, b.name_lsad
    from cam as c
    inner join boundary as b on b.layer = 'county' and ST_Intersects(b.geom, c.pt)
    order by c.camera_id, b.geoid
),

in_place as (
    select distinct on (c.camera_id) c.camera_id, b.geoid, b.name
    from cam as c
    inner join boundary as b on b.layer = 'place' and ST_Intersects(b.geom, c.pt)
    order by c.camera_id, b.geoid
),

county_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'county'
),

place_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'city'
)

select
    c.camera_id::text                                         as camera_id,
    c.osm_type::text                                          as osm_type,
    c.osm_id::bigint                                          as osm_id,
    c.osm_url::text                                           as osm_url,
    c.latitude::double precision                              as latitude,
    c.longitude::double precision                             as longitude,
    c.brand::text                                             as brand,
    c.operator::text                                          as operator,
    c.direction_degrees::double precision                     as direction_degrees,
    c.mount_type::text                                        as mount_type,
    c.surveillance_zone::text                                 as surveillance_zone,
    s.state_code::text                                        as state_code,
    {{ state_code_to_name('s.state_code') }}::text            as state,
    co.geoid::text                                            as county_geoid,
    co.name_lsad::text                                        as county_name,
    cj.jurisdiction_id::text                                  as county_jurisdiction_id,
    pl.geoid::text                                            as place_geoid,
    pl.name::text                                             as place_name,
    pj.jurisdiction_id::text                                  as place_jurisdiction_id,
    coalesce(pj.jurisdiction_id, cj.jurisdiction_id)::text    as jurisdiction_id,
    c.is_listed::boolean                                      as is_listed,
    c.first_seen_at::timestamptz                              as first_seen_at,
    c.last_seen_at::timestamptz                               as last_seen_at,
    'https://deflock.org/'::text                              as source_url,
    'ODbL'::text                                              as license,
    '© OpenStreetMap contributors · DeFlock'::text            as attribution
from cam as c
inner join in_state as s on s.camera_id = c.camera_id
left join in_county as co on co.camera_id = c.camera_id
left join county_j as cj on cj.geoid = co.geoid
left join in_place as pl on pl.camera_id = c.camera_id
left join place_j as pj on pj.geoid = pl.geoid
