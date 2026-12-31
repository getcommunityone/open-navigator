{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'places'], contract={'enforced': true},
    indexes=[
        {'columns': ['block_group_geoid']},
        {'columns': ['tract_geoid']},
        {'columns': ['zip', 'kind']},
        {'columns': ['jurisdiction_id', 'kind']},
        {'columns': ['county_jurisdiction_id', 'kind']},
    ],
) }}

/*
    public.nearby_place: what our maps hold around a reader, by neighborhood, tract, ZIP and town, for My block (#5848).
    Parks, bike paths and parking are in outdoor_place, with the same area columns.
    GRAIN: one row per kind and source record. PK: nearby_place_id. FK: jurisdiction_id, county_jurisdiction_id -> jurisdictions.

    A record has a block group and a tract only where its own point is known (is_exact). One placed at the middle of its ZIP or
    town is counted for that ZIP or town, never for a neighborhood.
      camera        alpr_camera, listed ones
      data_center   data_center_site, listed ones; most are known only by town
      food, shelter homeless_resource, by the same rules as POST /api/near-home; a shelter that keeps its location private is
                    never here, not even in a count
      health, jobs  care_location, job_resource
      crash         fatal_crash: the day is the first of its month, the finest date we hold
      nonprofit     the current IRS list, 501(c)(3) only, every faith and none alike. The point is never here: many are registered
                    at somebody's home. The ZIP and town are its mailing address's. It has a block group only where its street
                    address was placed on a point that 10 or fewer nonprofits share (a post office or a ZIP's middle holds more).
*/

with j as (
    select jurisdiction_id, geoid, name, state_code, jurisdiction_type
    from {{ ref('jurisdictions') }} where jurisdiction_type in ('county', 'city')
),

county_j as (select geoid, min(jurisdiction_id) as jurisdiction_id from j where jurisdiction_type = 'county' group by geoid),
place_j as (select geoid, min(jurisdiction_id) as jurisdiction_id from j where jurisdiction_type = 'city' group by geoid),

-- A town by its name, where one town in the state has it.
town_name as (
    select lower(name) as name_key, state_code, min(jurisdiction_id) as jurisdiction_id
    from j where jurisdiction_type = 'city' group by 1, 2 having count(*) = 1
),

pointed as (
    select 'camera'::text as kind, camera_id::text as source_id, nullif(brand, '')::text as name, nullif(operator, '')::text as detail,
        latitude, longitude, true as is_exact, null::text as zip, null::date as day,
        osm_url::text as source_url, attribution::text as attribution
    from {{ ref('alpr_camera') }} where is_listed

    union all
    select 'data_center', data_center_site_id, site_name,
        nullif(concat_ws(' · ', nullif(operator, ''), nullif(status, '')), ''),
        latitude, longitude, coordinate_precision in ('exact', 'address'), null, null, source_url, attribution
    from {{ ref('data_center_site') }} where is_listed and latitude is not null

    union all
    select case when resource_type = 'shelter' then 'shelter' else 'food' end, resource_id, name,
        nullif(concat_ws(', ', nullif(address, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, placed_by = 'point', left(zip, 5), null, coalesce(website_url, source_url), attribution
    from {{ ref('homeless_resource') }}
    where not location_withheld and latitude is not null
      and (
          resource_type = 'shelter'
          or (
              resource_type in ('food_pantry', 'foodbank', 'soup_kitchen', 'community_fridge', 'emergency_food')
              and (source <> 'feedam' or website_url is not null)
          )
      )

    union all
    select 'health', care_location_id, name, nullif(concat_ws(', ', nullif(address, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, true, left(zip, 5), null, coalesce(website_url, source_url), null
    from {{ ref('care_location') }} where latitude is not null

    union all
    select 'jobs', resource_id, name, nullif(concat_ws(', ', nullif(address_line1, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, true, left(zip, 5), null, website_url, null
    from {{ ref('job_resource') }} where latitude is not null

    union all
    select 'crash', fatal_crash_id, nullif(road_name, ''),
        deaths || case when deaths = 1 then ' person died' else ' people died' end,
        latitude, longitude, true, null, make_date(crash_year, greatest(coalesce(crash_month, 1), 1), 1), source_url, null
    from {{ ref('fatal_crash') }} where latitude is not null
),

org_point as (
    select ein, min(master_org_id) as master_org_id, min(zip5) as zip5, min(lat) as lat, min(lon) as lon
    from {{ ref('mdm_organization') }} where ein is not null group by ein
),

shared_point as (
    select lat, lon from org_point where lat is not null group by lat, lon having count(*) > 10
),

nonprofit as (
    select
        o.ein, btrim(o.name) as name, left(btrim(o.zip_code), 5) as zip, upper(o.state_code) as state_code, lower(btrim(o.city)) as city_key,
        o.irs_list_date, p.master_org_id,
        case when o.street ~ '^\s*\d' and o.street !~* '\mbox\M' and p.zip5 = left(btrim(o.zip_code), 5) and s.lat is null
            then st_setsrid(st_makepoint(p.lon, p.lat), 4326) end as pt
    from {{ source('bronze', 'bronze_organizations_nonprofits_irs') }} as o
    left join org_point as p on p.ein = o.ein
    left join shared_point as s on s.lat = p.lat and s.lon = p.lon
    where o.subsection = '03' and nullif(btrim(o.name), '') is not null
),

located as materialized (
    select kind || ':' || source_id as nearby_place_id, *, st_setsrid(st_makepoint(longitude, latitude), 4326) as pt from pointed
    union all
    select 'nonprofit:' || ein, 'nonprofit', ein, name, null, null, null, pt is not null, zip, null,
        'https://apps.irs.gov/app/eos/', null, pt
    from nonprofit
),

in_group as materialized (
    select distinct on (l.nearby_place_id) l.nearby_place_id, b.geoid, b.state_code
    from located as l
    join {{ source('bronze', 'bronze_census_block_group') }} as b on st_intersects(b.geom, l.pt)
    order by l.nearby_place_id, b.vintage desc, b.geoid
),

in_place as (
    select distinct on (l.nearby_place_id) l.nearby_place_id, b.geoid
    from located as l
    join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and st_intersects(b.geom, l.pt)
    where l.kind <> 'nonprofit'
    order by l.nearby_place_id, b.geoid
)

select
    l.nearby_place_id::text                                             as nearby_place_id,
    l.kind::text                                                        as kind,
    l.source_id::text                                                   as source_id,
    l.name::text                                                        as name,
    l.detail::text                                                      as detail,
    n.master_org_id::text                                               as master_org_id,
    l.latitude::double precision                                        as latitude,
    l.longitude::double precision                                       as longitude,
    l.is_exact::boolean                                                 as is_exact,
    l.day::date                                                         as day,
    case when l.is_exact then g.geoid end::text                         as block_group_geoid,
    case when l.is_exact then left(g.geoid, 11) end::text               as tract_geoid,
    coalesce(l.zip, case when l.is_exact then z.zip end)::text          as zip,
    coalesce(g.state_code, n.state_code)::text                          as state_code,
    {{ state_code_to_name('coalesce(g.state_code, n.state_code)') }}::text as state,
    cj.jurisdiction_id::text                                            as county_jurisdiction_id,
    case when l.kind = 'nonprofit' then t.jurisdiction_id
        else coalesce(pj.jurisdiction_id, cj.jurisdiction_id) end::text as jurisdiction_id,
    l.source_url::text                                                  as source_url,
    l.attribution::text                                                 as attribution
from located as l
left join nonprofit as n on l.kind = 'nonprofit' and n.ein = l.source_id
left join in_group as g on g.nearby_place_id = l.nearby_place_id
left join in_place as pl on pl.nearby_place_id = l.nearby_place_id
left join county_j as cj on cj.geoid = left(g.geoid, 5)
left join place_j as pj on pj.geoid = pl.geoid
left join town_name as t on t.name_key = n.city_key and t.state_code = n.state_code
left join {{ ref('census_tract_zip') }} as z on z.tract_geoid = left(g.geoid, 11)
where l.kind = 'nonprofit' or g.geoid is not null
