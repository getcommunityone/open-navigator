{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'places'], contract={'enforced': true},
    indexes=[
        {'columns': ['block_group_geoid']},
        {'columns': ['tract_geoid']},
        {'columns': ['zip', 'kind']},
        {'columns': ['jurisdiction_id', 'kind']},
        {'columns': ['town_jurisdiction_id', 'kind']},
        {'columns': ['county_jurisdiction_id', 'kind']},
        {'columns': ['kind', 'day']},
    ],
) }}

/*
    public.nearby_place: what our maps hold around a reader, by neighborhood, tract, ZIP and town, for My block (#5848).
    Parks, bike paths and parking are in outdoor_place, with the same area columns.
    GRAIN: one row per kind and source record. PK: nearby_place_id.
    FK: jurisdiction_id, town_jurisdiction_id, county_jurisdiction_id -> jurisdictions.

    is_exact says the record's own point is known. Only then has it a block group, a tract and a point here. A record known by
    its ZIP or town alone is counted for that ZIP or town, never for a neighborhood, so a town's total matches its other pages.
      camera        alpr_camera, listed ones
      data_center   data_center_site, listed ones; most are known only by town
      food, shelter homeless_resource, by the same rules as POST /api/near-home; a shelter that keeps its location private is
                    never here, not even in a count, and not as a nonprofit either
      health, jobs  care_location, job_resource
      crash         fatal_crash: the day is the first of its month, the finest date we hold
      nonprofit     organizations on the newest IRS list under 501(c)(3), every faith and none alike, by the ZIP and town of their
                    mailing address. Many are registered at somebody's home, and the points we hold for them name no address or
                    date, so they have no point, block group or tract.

    Towns: jurisdiction_id is the city the point is in, else the county. town_jurisdiction_id is the county subdivision (a New
    England town, a New Jersey or Pennsylvania township), which can hold a city or share its name, so a reader's place is matched
    against both.
*/

with j as (
    select jurisdiction_id, geoid, name, state_code, jurisdiction_type
    from {{ ref('jurisdictions') }} where jurisdiction_type in ('county', 'city', 'town')
),

county_j as (select geoid, min(jurisdiction_id) as jurisdiction_id from j where jurisdiction_type = 'county' group by geoid),
place_j as (select geoid, min(jurisdiction_id) as jurisdiction_id from j where jurisdiction_type = 'city' group by geoid),
town_j as (select geoid, min(jurisdiction_id) as jurisdiction_id from j where jurisdiction_type = 'town' group by geoid),

-- The government and the county most residents of a ZIP live under.
zip_place as (
    select distinct on (zcta) zcta as zip, jurisdiction_id
    from {{ ref('zip_jurisdiction_overlap') }} where layer = 'place' order by zcta, population desc, jurisdiction_id
),

zip_county as (
    select distinct on (zcta) zcta as zip, jurisdiction_id
    from {{ ref('zip_jurisdiction_overlap') }} where layer = 'county' order by zcta, population desc, jurisdiction_id
),

-- The city a mailing address names, where one city in the state has that name.
city_name as (
    select lower(name) as name_key, state_code, min(jurisdiction_id) as jurisdiction_id
    from j where jurisdiction_type = 'city' group by 1, 2 having count(*) = 1
),

-- The county most of a government's people live in, for an address whose ZIP is only post office boxes.
place_county as (
    select distinct on (p.jurisdiction_id) p.jurisdiction_id, c.jurisdiction_id as county_jurisdiction_id
    from {{ ref('zip_jurisdiction_overlap') }} as p
    join zip_county as c on c.zip = p.zcta
    where p.layer = 'place'
    group by p.jurisdiction_id, c.jurisdiction_id
    order by p.jurisdiction_id, sum(p.population) desc, c.jurisdiction_id
),

pointed as (
    select 'camera'::text as kind, camera_id::text as source_id, nullif(brand, '')::text as name, nullif(operator, '')::text as detail,
        latitude, longitude, true as is_exact, null::text as zip, null::text as own_jurisdiction_id,
        null::text as own_county_jurisdiction_id, null::text as own_state_code, null::date as day,
        osm_url::text as source_url, attribution::text as attribution
    from {{ ref('alpr_camera') }} where is_listed

    union all
    select 'data_center', data_center_site_id, site_name,
        nullif(concat_ws(' · ', nullif(operator, ''), nullif(status, '')), ''),
        latitude, longitude, latitude is not null and coordinate_precision in ('exact', 'address'),
        -- A site with no point is found by the ZIP at the end of its address.
        case when latitude is null then substring(address from '\m(\d{5})(?:-\d{4})?\s*$') end, null, null, state_code, null,
        source_url, coalesce(attribution, source_name)
    from {{ ref('data_center_site') }} where is_listed

    union all
    select case when resource_type = 'shelter' then 'shelter' else 'food' end, resource_id, name,
        nullif(concat_ws(', ', nullif(address, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, latitude is not null and placed_by = 'point', left(zip, 5), jurisdiction_id, county_jurisdiction_id,
        state_code, null, coalesce(website_url, source_url), attribution
    from {{ ref('homeless_resource') }}
    where not location_withheld
      and (
          resource_type = 'shelter'
          or (
              resource_type in ('food_pantry', 'foodbank', 'soup_kitchen', 'community_fridge', 'emergency_food')
              and (source <> 'feedam' or website_url is not null)
          )
      )

    union all
    select 'health', care_location_id, name, nullif(concat_ws(', ', nullif(address, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, latitude is not null, left(zip, 5), null, null, state_code, null, coalesce(website_url, source_url),
        case source
            when 'hrsa' then 'HRSA Data Warehouse (U.S. Health Resources and Services Administration)'
            when 'hifld' then 'Homeland Infrastructure Foundation-Level Data (HIFLD)'
            else source
        end
    from {{ ref('care_location') }}

    union all
    select 'jobs', resource_id, name, nullif(concat_ws(', ', nullif(address_line1, ''), nullif(city, ''), nullif(state_code, '')), ''),
        latitude, longitude, latitude is not null, left(zip, 5), null, null, state_code, null, website_url,
        'CareerOneStop, U.S. Department of Labor'
    from {{ ref('job_resource') }}

    union all
    select 'crash', fatal_crash_id, nullif(road_name, ''),
        deaths || case when deaths = 1 then ' person died' else ' people died' end,
        latitude, longitude, true, null, null, null, state_code,
        make_date(crash_year, case when crash_month between 1 and 12 then crash_month else 1 end, 1), source_url,
        'Fatality Analysis Reporting System (FARS), U.S. National Highway Traffic Safety Administration'
    from {{ ref('fatal_crash') }} where latitude is not null
),

-- The names of shelters that keep their location private: such a shelter isn't shown as a nonprofit either.
withheld as (
    select distinct {{ normalize_org_name('name') }} as name_key, lower(btrim(city)) as city_key, state_code
    from {{ ref('homeless_resource') }} where location_withheld and name is not null
),

listed_nonprofit as (
    select
        o.ein, btrim(o.name) as name, {{ normalize_org_name('o.name') }} as name_key, substring(btrim(o.zip_code) from '^\d{5}') as zip,
        upper(o.state_code) as state_code, lower(btrim(o.city)) as city_key
    from {{ source('bronze', 'bronze_organizations_nonprofits_irs') }} as o
    where o.subsection = '03' and nullif(btrim(o.name), '') is not null
      -- Only organizations on the newest list, as int_nonprofits_unified (#3789). One that left it stays in bronze.
      and o.irs_list_date is not distinct from (
          select max(irs_list_date) from {{ source('bronze', 'bronze_organizations_nonprofits_irs') }}
      )
      and o.name !~* '{{ private_shelter_terms() }}'
),

nonprofit as (
    select
        o.ein, o.name, o.zip, o.state_code, m.master_org_id,
        -- The city the address names when the ZIP reaches it (or has no residents to say), else the ZIP's main government.
        case when n.jurisdiction_id is not null and (zp.zip is null or exists (
            select 1 from {{ ref('zip_jurisdiction_overlap') }} as x
            where x.zcta = o.zip and x.layer = 'place' and x.jurisdiction_id = n.jurisdiction_id
        )) then n.jurisdiction_id else zp.jurisdiction_id end as jurisdiction_id,
        zc.jurisdiction_id as zip_county_jurisdiction_id
    from listed_nonprofit as o
    left join city_name as n on n.name_key = o.city_key and n.state_code = o.state_code
    left join zip_place as zp on zp.zip = o.zip
    left join zip_county as zc on zc.zip = o.zip
    left join (
        select ein, min(master_org_id) as master_org_id from {{ ref('mdm_organization') }} where length(ein) = 9 group by ein
    ) as m on m.ein = o.ein
    where not exists (
        select 1 from withheld as w where w.name_key = o.name_key and w.city_key = o.city_key and w.state_code = o.state_code
    )
),

located as materialized (
    select kind || ':' || source_id as nearby_place_id, *,
        case when latitude is not null and longitude is not null then st_setsrid(st_makepoint(longitude, latitude), 4326) end as pt
    from pointed
),

in_group as materialized (
    select distinct on (l.nearby_place_id) l.nearby_place_id, b.geoid, b.state_code
    from located as l
    join {{ source('bronze', 'bronze_census_block_group') }} as b on st_intersects(b.geom, l.pt)
    order by l.nearby_place_id, b.vintage desc, b.geoid
),

in_place as materialized (
    select distinct on (l.nearby_place_id) l.nearby_place_id, b.geoid
    from located as l
    join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and st_intersects(b.geom, l.pt)
    order by l.nearby_place_id, b.geoid
),

in_town as materialized (
    select distinct on (l.nearby_place_id) l.nearby_place_id, b.geoid
    from located as l
    join {{ ref('stg_census_boundary') }} as b on b.layer = 'cousub' and st_intersects(b.geom, l.pt)
    order by l.nearby_place_id, b.geoid
),

placed as (
    select
        l.nearby_place_id, l.kind, l.source_id, l.name, l.detail, null::text as master_org_id,
        case when l.is_exact then l.latitude end                                as latitude,
        case when l.is_exact then l.longitude end                               as longitude,
        l.is_exact, l.day,
        case when l.is_exact then g.geoid end                                   as block_group_geoid,
        coalesce(l.zip, case when l.is_exact then z.zip end)                    as zip,
        coalesce(g.state_code, l.own_state_code)                                as state_code,
        coalesce(l.own_jurisdiction_id, pj.jurisdiction_id, cj.jurisdiction_id, zp.jurisdiction_id) as jurisdiction_id,
        tj.jurisdiction_id                                                      as town_jurisdiction_id,
        coalesce(l.own_county_jurisdiction_id, cj.jurisdiction_id, zc.jurisdiction_id) as county_jurisdiction_id,
        l.source_url, l.attribution
    from located as l
    left join in_group as g on g.nearby_place_id = l.nearby_place_id
    left join in_place as pl on pl.nearby_place_id = l.nearby_place_id
    left join in_town as tw on tw.nearby_place_id = l.nearby_place_id
    left join county_j as cj on cj.geoid = left(g.geoid, 5)
    left join place_j as pj on pj.geoid = pl.geoid
    left join town_j as tj on tj.geoid = tw.geoid
    left join {{ ref('census_tract_zip') }} as z on z.tract_geoid = left(g.geoid, 11)
    left join zip_place as zp on l.pt is null and zp.zip = l.zip
    left join zip_county as zc on l.pt is null and zc.zip = l.zip
    -- A point outside every U.S. block group (offshore, or across a border) is left out.
    where g.geoid is not null
       or (l.pt is null and (l.zip is not null or l.own_jurisdiction_id is not null))

    union all
    select
        'nonprofit:' || n.ein, 'nonprofit', n.ein, n.name, null, n.master_org_id, null, null, false, null, null, n.zip, n.state_code,
        n.jurisdiction_id, null, coalesce(n.zip_county_jurisdiction_id, pc.county_jurisdiction_id),
        'https://apps.irs.gov/app/eos/', 'Internal Revenue Service, Exempt Organizations Business Master File'
    from nonprofit as n
    left join place_county as pc on pc.jurisdiction_id = n.jurisdiction_id
)

select
    nearby_place_id::text                       as nearby_place_id,
    kind::text                                  as kind,
    source_id::text                             as source_id,
    name::text                                  as name,
    detail::text                                as detail,
    master_org_id::text                         as master_org_id,
    latitude::double precision                  as latitude,
    longitude::double precision                 as longitude,
    is_exact::boolean                           as is_exact,
    day::date                                   as day,
    block_group_geoid::text                     as block_group_geoid,
    left(block_group_geoid, 11)::text           as tract_geoid,
    zip::text                                   as zip,
    state_code::text                            as state_code,
    {{ state_code_to_name('state_code') }}::text as state,
    county_jurisdiction_id::text                as county_jurisdiction_id,
    town_jurisdiction_id::text                  as town_jurisdiction_id,
    jurisdiction_id::text                       as jurisdiction_id,
    source_url::text                            as source_url,
    attribution::text                           as attribution
from placed
