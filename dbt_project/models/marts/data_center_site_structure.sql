{{ config(materialized='table') }}
/*
    The building of each data center site (#2557), from FEMA / Oak Ridge National Laboratory USA Structures
    (CC BY 4.0). Grain: one row per data center site with a matched building; a site with none has no row and keeps
    its point.

    The loader keeps every building within 150 m of the site's point; this picks one, never a house:
      contains_point  the non-residential building the site's point falls inside;
      nearest_large   else the nearest non-residential building of at least 20,000 sq ft within 100 m.
    A point that lands among houses or small buildings gets no outline rather than a guessed one.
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
        c.data_center_site_id,
        s.structure_uuid,
        s.occupancy_class,
        s.primary_occupancy,
        s.square_feet,
        s.height_m,
        s.image_date,
        s.geom,
        st_intersects(s.geom, site.pt)                         as contains_point,
        st_distance(s.geom::geography, site.pt::geography)     as distance_m
    from {{ ref('stg_data_center_structure_candidate') }} as c
    inner join {{ ref('stg_usa_structure') }} as s on s.structure_uuid = c.structure_uuid
    inner join site on site.data_center_site_id = c.data_center_site_id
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
    select distinct on (data_center_site_id) *
    from matched
    where match_method is not null
    order by data_center_site_id, contains_point desc, distance_m, square_feet desc nulls last, structure_uuid
)

select
    p.data_center_site_id::text                                     as data_center_site_id,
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
    site.state::text                                                as state,
    'https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24'::text as source_url,
    'CC BY 4.0'::text                                               as license,
    'USA Structures: Oak Ridge National Laboratory and FEMA Geospatial Response Office'::text as attribution
from pick as p
inner join site on site.data_center_site_id = p.data_center_site_id
