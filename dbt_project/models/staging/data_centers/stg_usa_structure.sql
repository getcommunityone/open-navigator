/*
    USA Structures building outlines near data center sites (#2557), typed. Grain: one row per building (UUID).
    FEMA / Oak Ridge National Laboratory, CC BY 4.0. The outline stays PostGIS geometry for the site match.
*/
select
    structure_uuid::text                  as structure_uuid,
    build_id::bigint                      as build_id,
    nullif(trim(occ_cls), '')::text       as occupancy_class,
    nullif(trim(prim_occ), '')::text      as primary_occupancy,
    nullif(trim(sec_occ), '')::text       as secondary_occupancy,
    sqfeet::double precision              as square_feet,
    height::double precision              as height_m,
    nullif(trim(prop_st), '')::text       as state_code,
    image_date::date                      as image_date,
    geom,
    last_seen_at::timestamptz             as last_seen_at
from {{ source('bronze', 'bronze_usa_structure') }}
