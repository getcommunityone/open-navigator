/*
    Staging: parks, playgrounds, bike paths and lanes, bike racks and parking (#5847).
    Source: Overture Maps and OpenStreetMap US's Layercake, through ingestion.osm.outdoors.
    ODbL: credit "© OpenStreetMap contributors, Overture Maps Foundation" wherever a place shows.
    Grain: one row per source record and kind in its layer's newest load. The loader never removes a place, so one that a newer
    release no longer has is left behind with its older last_seen_at and dropped here.

    parking_spaces and accessible_spaces are the numbers a mapper recorded, and null when none is recorded or it isn't a whole
    number (a mapper can write "yes" or "20-30"). They are never worked out from the size of the lot.
*/

with src as (
    select * from {{ source('bronze', 'bronze_overture_outdoor_place') }}
),

newest as (
    select layer, max(last_seen_at) as last_seen_at from src group by layer
)

select
    s.source || ':' || s.source_id || ':' || s.kind          as outdoor_place_id,
    s.kind,
    nullif(btrim(s.name), '')                                as name,
    s.latitude,
    s.longitude,
    case when s.kind = 'parking' and s.tags ->> 'capacity' ~ '^[1-9][0-9]{0,4}$'
        then (s.tags ->> 'capacity')::integer end            as parking_spaces,
    case when s.kind = 'parking' and s.tags ->> 'capacity:disabled' ~ '^[0-9]{1,4}$'
        then (s.tags ->> 'capacity:disabled')::integer end   as accessible_spaces,
    case when s.kind = 'bike_parking' and s.tags ->> 'capacity' ~ '^[1-9][0-9]{0,3}$'
        then (s.tags ->> 'capacity')::integer end            as bike_spaces,
    case when s.kind = 'sports_field' then nullif(replace(s.tags ->> 'sport', '_', ' '), '') end as sport,
    case when s.kind = 'parking' then s.tags ->> 'parking' end as parking_type,
    lower(s.tags ->> 'access')                               as access,
    case lower(s.tags ->> 'fee') when 'yes' then true when 'no' then false end as has_fee,
    s.area_sq_m,
    s.length_m,
    s.line_wkt,
    -- OpenStreetMap's own page for the record: n, w or r and its number.
    case when s.osm_ref ~ '^[nwr][0-9]+$' then
        'https://www.openstreetmap.org/'
        || case left(s.osm_ref, 1) when 'n' then 'node' when 'w' then 'way' else 'relation' end
        || '/' || substr(s.osm_ref, 2)
    end                                                      as source_url,
    s.last_seen_at                                           as loaded_at
from src as s
inner join newest as n on n.layer = s.layer and n.last_seen_at = s.last_seen_at
where coalesce(lower(s.tags ->> 'access'), '') not in ('private', 'no')
