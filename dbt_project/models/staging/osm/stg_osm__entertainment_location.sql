/*
    Staging: named music venues, arenas and stadiums, and parks from OpenStreetMap (#3978).
    Source: OpenStreetMap US's bulk file through ingestion.osm.layercake and ingestion.osm.entertainment_locations.
    ODbL: credit "© OpenStreetMap contributors" wherever a place shows.
    Grain: one row per OpenStreetMap feature (osm_type, osm_id) in the newest load. The loader never removes a place, so
    one that a newer extract no longer has is left behind with its older last_seen_at and dropped here.
*/

with src as (
    select * from {{ source('bronze', 'bronze_osm_entertainment_location') }}
),

newest as (
    select max(last_seen_at) as last_seen_at from src
)

select
    'osm:' || s.osm_type || '/' || s.osm_id::text as entertainment_location_id,
    btrim(s.name)                                 as name,
    s.location_kind,
    s.latitude,
    s.longitude,
    s.source_url,
    s.last_seen_at                                as loaded_at
from src as s
inner join newest as n on n.last_seen_at = s.last_seen_at
