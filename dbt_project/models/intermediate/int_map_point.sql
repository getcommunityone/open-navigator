{{ config(
    materialized='table', tags=['intermediate', 'places'],
    indexes=[{'columns': ['geom'], 'type': 'gist'}],
    post_hook="analyze {{ this }}",
) }}

/*
    The point of every record that nearby_place and outdoor_place put in an area (#5847, #5848).
    Grain: one row per record_id, which is the id the record has in its table there. A record with no point is not here.
    A table with a spatial index, so int_map_point_area can go through the areas and pick up their points.
*/

with point as (
    select outdoor_place_id as record_id, longitude, latitude from {{ ref('stg_overture__outdoor_place') }}
    union all
    select 'camera:' || camera_id, longitude, latitude from {{ ref('alpr_camera') }} where is_listed
    union all
    select 'data_center:' || data_center_site_id, longitude, latitude from {{ ref('data_center_site') }} where is_listed
    union all
    select case when resource_type = 'shelter' then 'shelter:' else 'food:' end || resource_id, longitude, latitude
    from {{ ref('homeless_resource') }} where not location_withheld
    union all
    select 'health:' || care_location_id, longitude, latitude from {{ ref('care_location') }}
    union all
    select 'jobs:' || resource_id, longitude, latitude from {{ ref('job_resource') }}
    union all
    select 'crash:' || fatal_crash_id, longitude, latitude from {{ ref('fatal_crash') }}
)

select record_id::text as record_id, st_setsrid(st_makepoint(longitude, latitude), 4326)::geometry(Point, 4326) as geom
from point
where longitude is not null and latitude is not null
