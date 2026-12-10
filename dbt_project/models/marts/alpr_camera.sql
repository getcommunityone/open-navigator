{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['state_code']},
        {'columns': ['county_jurisdiction_id']},
        {'columns': ['jurisdiction_id']},
    ],
) }}
/*
    License plate reader (ALPR) cameras placed in their state, county and city (#2229).
    Grain: one row per camera (OSM element) inside a U.S. county (or county equivalent).

    Source: DeFlock (https://deflock.org/), OpenStreetMap-derived, ODbL. Every row carries
    attribution and osm_url so the map can credit "© OpenStreetMap contributors · DeFlock"
    and link each camera to its source record.

    Placement is point-in-polygon (PostGIS ST_Intersects) against the Census 1:500k
    boundaries (stg_census_boundary). county_jurisdiction_id / place_jurisdiction_id are our
    jurisdictions with the same GEOID (county: 5 digits; city: the 7-digit place GEOID).
    jurisdiction_id is the city when the camera is inside one, else the county. A point on a
    shared border takes the lowest GEOID, so each camera has one row. The state is the
    county's (a county lies in one state), so there is no separate state-polygon join (state
    outlines are slow to test). Cameras outside every county polygon (offshore or outside the
    U.S.) are left out.

    facing_degrees (#2954): every way the camera faces, whole degrees clockwise from north
    (0-359), sorted, duplicates removed. DeFlock writes it one of three ways: `directions`
    (a list such as [90, 270] for a camera facing several ways), `direction` (one number) or
    `directionCardinal` (a compass word, N to NNW, 22.5 degrees apart). The list wins, then the
    number, then the word. Null when the camera's direction isn't mapped: never guessed.
*/

with cam as materialized (
    select
        *,
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) as pt
    from {{ ref('stg_deflock_alpr_camera') }}
),

in_county as (
    select distinct on (c.camera_id) c.camera_id, b.geoid, b.name_lsad, b.state_code
    from cam as c
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, c.pt)
    order by c.camera_id, b.geoid
),

in_place as (
    select distinct on (c.camera_id) c.camera_id, b.geoid, b.name
    from cam as c
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and ST_Intersects(b.geom, c.pt)
    order by c.camera_id, b.geoid
),

county_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'county'
),

place_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'city'
),

facing as (
    select
        c.camera_id,
        (
            select array_agg(distinct d order by d)
            from (
                select ((round(x::numeric)::int % 360) + 360) % 360 as d
                from jsonb_array_elements_text(
                    case when c.directions ~ '^\[.*\]$' then c.directions::jsonb else '[]'::jsonb end
                ) as x
                where x ~ '^-?[0-9]+(\.[0-9]+)?$'
            ) as l
        )                                                     as from_list,
        case when c.direction_degrees is not null
            then array[((round(c.direction_degrees::numeric)::int % 360) + 360) % 360]
        end                                                   as from_number,
        case when upper(btrim(c.direction_cardinal)) in
            ('N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW')
            then array[round(22.5 * (array_position(
                array['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'],
                upper(btrim(c.direction_cardinal))) - 1))::int % 360]
        end                                                   as from_word
    from cam as c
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
    coalesce(f.from_list, f.from_number, f.from_word)::integer[] as facing_degrees,
    c.mount_type::text                                        as mount_type,
    c.surveillance_zone::text                                 as surveillance_zone,
    co.state_code::text                                       as state_code,
    {{ state_code_to_name('co.state_code') }}::text           as state,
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
inner join in_county as co on co.camera_id = c.camera_id
left join county_j as cj on cj.geoid = co.geoid
left join in_place as pl on pl.camera_id = c.camera_id
left join place_j as pj on pj.geoid = pl.geoid
left join facing as f on f.camera_id = c.camera_id
