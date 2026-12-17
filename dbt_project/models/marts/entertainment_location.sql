{{ config(
    materialized='table',
    indexes=[
        {'columns': ['longitude', 'latitude']},
        {'columns': ['state_code', 'location_kind']},
        {'columns': ['jurisdiction_id']},
    ],
) }}

/*
    public.entertainment_location: music venues, arenas and stadiums, and parks, for the Entertainment map's
    "Venues and parks" layer (#3978).
    Grain: one row per OpenStreetMap feature inside a U.S. county. ODbL: credit "© OpenStreetMap contributors".

    Placed by point-in-polygon on the Census boundaries, as alpr_camera is: the state is the county's, and
    jurisdiction_id is the city or town when the point is inside one, else the county. A point on a shared border takes
    the lowest GEOID. A place in no U.S. county (offshore, Canada, Mexico) is left out.

    What it can't say: OpenStreetMap is mapped by volunteers, so a count here is what is mapped, not what exists.

    PK : entertainment_location_id = 'osm:<type>/<id>'
    FK : jurisdiction_id -> jurisdictions
*/

with place as materialized (
    select *, ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) as pt
    from {{ ref('stg_osm__entertainment_location') }}
),

in_county as (
    select distinct on (p.entertainment_location_id) p.entertainment_location_id, b.geoid, b.state_code
    from place as p
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, p.pt)
    order by p.entertainment_location_id, b.geoid
),

in_place as (
    select distinct on (p.entertainment_location_id) p.entertainment_location_id, b.geoid
    from place as p
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and ST_Intersects(b.geom, p.pt)
    order by p.entertainment_location_id, b.geoid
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
    p.entertainment_location_id::text                      as entertainment_location_id,
    p.name::text                                           as name,
    p.location_kind::text                                  as location_kind,
    p.latitude::double precision                           as latitude,
    p.longitude::double precision                          as longitude,
    coalesce(pj.jurisdiction_id, cj.jurisdiction_id)::text as jurisdiction_id,
    cj.jurisdiction_id::text                               as county_jurisdiction_id,
    upper(c.state_code)::text                              as state_code,
    {{ state_code_to_name('upper(c.state_code)') }}::text  as state,
    p.source_url::text                                     as source_url,
    p.loaded_at::timestamptz                               as loaded_at
from place as p
inner join in_county as c on c.entertainment_location_id = p.entertainment_location_id
left join county_j as cj on cj.geoid = c.geoid
left join in_place as pl on pl.entertainment_location_id = p.entertainment_location_id
left join place_j as pj on pj.geoid = pl.geoid
