{{ config(materialized='table') }}
/*
    The OpenStreetMap outline of each data center site (#2642). Grain: one row per data center site with a matched
    outline; a site with none has no row and keeps its point. ODbL: credit "© OpenStreetMap contributors".

      contains_point  the outline the site's point falls inside;
      nearest         else the nearest outline within 200 m.
    #2557's USA Structures outline (data_center_site_structure) is the first choice; this fills where it has no
    match, or where OSM tags the building data_center.
*/

with site as (
    select
        data_center_site_id,
        state_code,
        state,
        st_setsrid(st_makepoint(longitude, latitude), 4326) as pt
    from {{ ref('data_center_site') }}
    where latitude is not null and longitude is not null
),

candidate as (
    select
        site.data_center_site_id,
        site.state_code,
        site.state,
        f.osm_type,
        f.osm_id,
        f.name,
        f.operator,
        f.geom,
        f.as_of,
        st_intersects(f.geom, site.pt)                       as contains_point,
        st_distance(f.geom::geography, site.pt::geography)   as distance_m
    from site
    inner join {{ ref('stg_osm_data_center_footprint') }} as f
        on st_dwithin(f.geom::geography, site.pt::geography, 200)
),

pick as (
    select distinct on (data_center_site_id) *
    from candidate
    order by data_center_site_id, contains_point desc, distance_m, osm_type, osm_id
)

select
    data_center_site_id::text                                        as data_center_site_id,
    osm_type::text                                                   as osm_type,
    osm_id::bigint                                                   as osm_id,
    case when contains_point then 'contains_point' else 'nearest' end::text as match_method,
    round(distance_m::numeric, 1)::double precision                  as match_meters,
    name::text                                                       as name,
    operator::text                                                   as operator,
    st_asgeojson(geom, 6)::text                                      as geometry_geojson,
    round(st_y(st_centroid(geom))::numeric, 6)::double precision     as centroid_latitude,
    round(st_x(st_centroid(geom))::numeric, 6)::double precision     as centroid_longitude,
    state_code::text                                                 as state_code,
    state::text                                                      as state,
    as_of::timestamptz                                               as as_of,
    'https://www.openstreetmap.org/' || osm_type || '/' || osm_id    as source_url,
    'ODbL'::text                                                     as license,
    '© OpenStreetMap contributors'::text                             as attribution
from pick
