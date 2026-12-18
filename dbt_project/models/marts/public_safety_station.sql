{{ config(
    materialized='table',
    indexes=[
        {'columns': ['longitude', 'latitude']},
        {'columns': ['state_code', 'station_kind']},
        {'columns': ['jurisdiction_id']},
    ],
) }}

/*
    public.public_safety_station: fire, EMS and police stations for the "Stations" layer on the Fire and EMS and the
    Police staffing maps (#4220).
    Grain: one row per USGS National Structures Dataset station inside a U.S. county. Public domain (U.S. Geological
    Survey, The National Map).

    station_kind: 'fire_ems' (USGS layer 16, Fire Stations/EMS Stations, FCode 74026: USGS keeps fire and EMS stations
    under one code, so they are not told apart) or 'police' (layer 18, Police Stations, FCode 74034).

    Placed by point-in-polygon on the Census boundaries, as entertainment_location is: the state is the county's, and
    jurisdiction_id is the city or town when the point is inside one, else the county. A point on a shared border takes
    the lowest GEOID. A station in no U.S. county is left out.

    What it can't say: USGS updates records on its own schedule (source_updated_on is each record's date, some years
    old), and the source has no phone numbers. A count here is what USGS lists, not every station that exists.

    PK : public_safety_station_id = 'usgs:<permanent identifier>'
    FK : jurisdiction_id -> jurisdictions
    FK : county_jurisdiction_id -> jurisdictions
*/

with station as materialized (
    select *, ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) as pt
    from {{ ref('stg_usgs__structure') }}
    where name is not null and latitude is not null and longitude is not null
),

in_county as (
    select distinct on (s.public_safety_station_id) s.public_safety_station_id, b.geoid, b.state_code
    from station as s
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, s.pt)
    order by s.public_safety_station_id, b.geoid
),

in_place as (
    select distinct on (s.public_safety_station_id) s.public_safety_station_id, b.geoid
    from station as s
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and ST_Intersects(b.geom, s.pt)
    order by s.public_safety_station_id, b.geoid
),

county_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'county' group by geoid
),

place_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }} where jurisdiction_type = 'city' group by geoid
)

select
    s.public_safety_station_id::text                                    as public_safety_station_id,
    (case when s.layer_id = 'police' then 'police' else 'fire_ems' end)::text as station_kind,
    s.name::text                                                        as name,
    s.address::text                                                     as address,
    s.city::text                                                        as city,
    s.zip::text                                                         as zip,
    s.latitude::double precision                                        as latitude,
    s.longitude::double precision                                       as longitude,
    coalesce(pj.jurisdiction_id, cj.jurisdiction_id)::text              as jurisdiction_id,
    cj.jurisdiction_id::text                                            as county_jurisdiction_id,
    upper(c.state_code)::text                                           as state_code,
    {{ state_code_to_name('upper(c.state_code)') }}::text               as state,
    'https://carto.nationalmap.gov/arcgis/rest/services/structures/MapServer'::text as source_url,
    s.source_updated_on::date                                           as source_updated_on,
    s.last_seen_at::timestamptz                                         as loaded_at
from station as s
inner join in_county as c on c.public_safety_station_id = s.public_safety_station_id
left join county_j as cj on cj.geoid = c.geoid
left join in_place as pl on pl.public_safety_station_id = s.public_safety_station_id
left join place_j as pj on pj.geoid = pl.geoid
