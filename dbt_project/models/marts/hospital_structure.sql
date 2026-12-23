{{ config(materialized='table') }}
/*
    The building of each hospital (#2564), from FEMA / Oak Ridge National Laboratory USA Structures (CC BY 4.0), same
    rule as data_center_site_structure (#2557). Grain: one row per HIFLD hospital with a matched building; a hospital
    with none has no row and keeps its point.

    The loader keeps every building within 150 m of the hospital's point; this picks one, never a house:
      contains_point  the non-residential building the point falls inside;
      nearest_large   else the nearest non-residential building of at least 20,000 sq ft within 100 m.
    The hospital is care_location (kind = 'hospital'; care_location_id = 'hifld:' || HIFLD record id).
*/

with site as (
    select
        care_location_id,
        replace(care_location_id, 'hifld:', '') as hifld_hospital_id,
        state_code,
        st_setsrid(st_makepoint(longitude, latitude), 4326) as pt
    from {{ ref('care_location') }}
    where kind = 'hospital' and latitude is not null and longitude is not null
),

candidate as (
    select
        site.care_location_id,
        s.structure_uuid,
        s.occupancy_class,
        s.primary_occupancy,
        s.square_feet,
        s.height_m,
        s.image_date,
        s.geom,
        st_intersects(s.geom, site.pt)                         as contains_point,
        st_distance(s.geom::geography, site.pt::geography)     as distance_m
    from {{ ref('stg_hospital_structure_candidate') }} as c
    inner join {{ ref('stg_usa_structure') }} as s on s.structure_uuid = c.structure_uuid
    inner join site on site.hifld_hospital_id = c.hifld_hospital_id
    where coalesce(s.occupancy_class, '') <> 'Residential'
),

matched as (
    select
        *,
        case
            when contains_point then 'contains_point'
            when square_feet >= 20000 and distance_m <= 100 then 'nearest_large'
        end as match_method
    from candidate
),

pick as (
    select distinct on (care_location_id) *
    from matched
    where match_method is not null
    order by care_location_id, contains_point desc, distance_m, square_feet desc nulls last, structure_uuid
)

select
    p.care_location_id::text                                         as care_location_id,
    p.structure_uuid::text                                          as structure_uuid,
    p.match_method::text                                            as match_method,
    round(p.distance_m::numeric, 1)::double precision               as distance_m,
    p.occupancy_class::text                                         as occupancy_class,
    p.primary_occupancy::text                                       as primary_occupancy,
    round(p.square_feet::numeric)::double precision                 as square_feet,
    p.height_m::double precision                                    as height_m,
    st_asgeojson(p.geom, 6)::text                                   as footprint_geojson,
    round(st_y(st_centroid(p.geom))::numeric, 6)::double precision  as centroid_latitude,
    round(st_x(st_centroid(p.geom))::numeric, 6)::double precision  as centroid_longitude,
    p.image_date::date                                              as image_date,
    site.state_code::text                                           as state_code,
    {{ state_code_to_name('site.state_code') }}::text                    as state,
    'https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24'::text as source_url,
    'CC BY 4.0'::text                                               as license,
    'USA Structures: Oak Ridge National Laboratory and FEMA Geospatial Response Office'::text as attribution
from pick as p
inner join site on site.care_location_id = p.care_location_id
