/*
    OpenStreetMap data center outlines (#2642). Grain: one row per OSM element (osm_type, osm_id).
    ODbL: credit "© OpenStreetMap contributors" wherever an outline shows.
*/
select
    osm_type::text                                  as osm_type,
    osm_id::bigint                                  as osm_id,
    name::text                                      as name,
    operator::text                                  as operator,
    geometry_geojson::jsonb                         as geometry_geojson,
    st_makevalid(st_setsrid(st_geomfromgeojson(geometry_geojson::text), 4326)) as geom,
    last_seen_at::timestamptz                       as as_of
from {{ source('bronze', 'bronze_osm_data_center_footprint') }}
