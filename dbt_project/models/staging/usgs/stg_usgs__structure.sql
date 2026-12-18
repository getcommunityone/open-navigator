/*
    Staging: fire, EMS and police stations from the USGS National Structures Dataset (#4220).
    Source: bronze.bronze_usgs_structure, landed by `python -m ingestion.usgs.structures` from The National Map's
    structures service (layer 16, Fire Stations/EMS Stations; layer 18, Police Stations). Federal data, public domain.
    Grain: one row per (layer_id, feature_id) in each layer's latest read. feature_id is USGS's permanent identifier.

    Every feature of one read carries the same last_seen_at, so a station USGS has since removed keeps its old date in
    bronze and is left out here. A record without a point is left out.
*/

with latest as (
    select layer_id, max(last_seen_at) as read_at
    from {{ source('bronze', 'bronze_usgs_structure') }}
    group by layer_id
)

select
    'usgs:' || b.feature_id                                              as public_safety_station_id,
    b.layer_id,
    b.feature_id,
    (b.properties ->> 'fcode')::integer                                  as fcode,
    nullif(btrim(b.properties ->> 'name'), '')                           as name,
    nullif(btrim(b.properties ->> 'address'), '')                        as address,
    nullif(btrim(b.properties ->> 'city'), '')                           as city,
    upper(nullif(btrim(b.properties ->> 'state'), ''))                   as source_state_code,
    nullif(btrim(b.properties ->> 'zipcode'), '')                        as zip,
    (b.geometry -> 'coordinates' ->> 1)::double precision                as latitude,
    (b.geometry -> 'coordinates' ->> 0)::double precision                as longitude,
    -- loaddate is epoch milliseconds: when USGS last updated this record.
    (to_timestamp((b.properties ->> 'loaddate')::bigint / 1000.0) at time zone 'UTC')::date
                                                                         as source_updated_on,
    b.last_seen_at
from {{ source('bronze', 'bronze_usgs_structure') }} as b
join latest on latest.layer_id = b.layer_id and latest.read_at = b.last_seen_at
where b.geometry ->> 'type' = 'Point'
