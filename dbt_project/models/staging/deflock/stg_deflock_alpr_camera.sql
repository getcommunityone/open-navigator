/*
    Staging: license plate reader (ALPR) cameras mapped by DeFlock on OpenStreetMap (#2225).
    Source: DeFlock (https://deflock.org/), OpenStreetMap-derived, ODbL (credit
    "© OpenStreetMap contributors" and DeFlock).
    Grain: one row per OSM element (osm_type, osm_id).

    is_listed is true when the camera was in the newest load. A camera that leaves DeFlock's
    file keeps its row (is_listed = false, last_seen_at = the last load that listed it).
    Values are DeFlock's tags as written; a missing tag is null, never filled in.
*/

with src as (
    select * from {{ source('bronze', 'bronze_deflock_alpr_camera') }}
),

newest as (
    select max(last_seen_at) as last_seen_at from src
)

select
    s.osm_type || '/' || s.osm_id::text                                   as camera_id,
    s.osm_type,
    s.osm_id,
    'https://www.openstreetmap.org/' || s.osm_type || '/' || s.osm_id::text as osm_url,
    s.osm_version,
    s.osm_timestamp,
    s.longitude,
    s.latitude,
    nullif(btrim(s.record -> 'properties' ->> 'brand'), '')               as brand,
    nullif(btrim(s.record -> 'properties' ->> 'operator'), '')            as operator,
    case
        when (s.record -> 'properties' ->> 'direction') ~ '^-?[0-9]+(\.[0-9]+)?$'
            then (s.record -> 'properties' ->> 'direction')::double precision
    end                                                                    as direction_degrees,
    nullif(btrim(s.record -> 'properties' ->> 'directions'), '')          as directions,
    nullif(btrim(s.record -> 'properties' ->> 'directionCardinal'), '')   as direction_cardinal,
    nullif(btrim(s.record -> 'properties' ->> 'mountType'), '')           as mount_type,
    nullif(btrim(s.record -> 'properties' ->> 'surveillanceZone'), '')    as surveillance_zone,
    s.source_url,
    s.last_seen_at = n.last_seen_at                                        as is_listed,
    s.first_seen_at,
    s.last_seen_at
from src as s
cross join newest as n
