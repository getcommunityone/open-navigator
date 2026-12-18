{#- The bronze table can be absent on a fresh warehouse (loaded by ``python -m ingestion.census.block_groups``). Until it
    exists the model reads an empty, typed stand-in, so a build never fails. -#}
{%- set bg_rel = adapter.get_relation(database=target.database, schema='bronze', identifier='bronze_census_block_group') if execute else none -%}

/*
    public.census_block_group — the area a reader saves to follow their neighborhood (#4216, MAP-5.1).

    GRAIN: one row per Census block group (about 600 to 3,000 people), newest vintage. The polygons stay in bronze: the
    API measures from a point inside the area, never from anyone's home. U.S. Census Bureau, public domain.

    latitude / longitude: a point inside the polygon (ST_PointOnSurface).
    jurisdiction_id: who governs that point, by the order governing_body.py uses: the incorporated place when it is a
    government, else the town or township when it is one, else the city a county is merged with (Nashville, Louisville, as in
    zip_jurisdiction_overlap), else the county. A block group can cross a city line, so this is
    the area's own answer, not any one address's.

    PK : geoid    FK : jurisdiction_id, county_jurisdiction_id -> jurisdictions
*/

with

src as (
{%- if bg_rel is not none or not execute %}
    select geoid, vintage, state_code, county_geoid, geom
    from {{ source('bronze', 'bronze_census_block_group') }}
{%- else %}
    select null::text as geoid, null::integer as vintage, null::text as state_code, null::text as county_geoid,
           null::geometry as geom
    where false
{%- endif %}
),

areas as materialized (
    select
        geoid, vintage, state_code, county_geoid,
        st_pointonsurface(geom)                              as point,
        st_area(geom::geography) / 2589988.110336            as area_sq_miles
    from src
    where vintage = (select max(vintage) from src)
),

j as (
    select jurisdiction_id, geoid, jurisdiction_category, is_government, governing_jurisdiction_id, governing_basis
    from {{ ref('jurisdictions') }}
),

governed as (
    -- A point on a shared edge can fall in two polygons: the lowest id wins, so a rebuild gives the same answer.
    select
        a.geoid,
        min(j.jurisdiction_id) filter (where b.layer = 'place' and j.jurisdiction_category = 'municipality')  as place_id,
        min(j.jurisdiction_id) filter (where b.layer = 'cousub' and j.jurisdiction_category = 'township')     as town_id
    from areas a
    join {{ ref('stg_census_boundary') }} b on b.layer in ('place', 'cousub') and st_intersects(b.geom, a.point)
    join j on j.geoid = b.geoid and j.is_government
    group by a.geoid
)

select
    a.geoid::text                                            as geoid,
    a.vintage::integer                                       as vintage,
    a.state_code::text                                       as state_code,
    {{ state_code_to_name('a.state_code') }}::text           as state,
    round(st_y(a.point)::numeric, 5)::double precision       as latitude,
    round(st_x(a.point)::numeric, 5)::double precision       as longitude,
    round(a.area_sq_miles::numeric, 3)::double precision     as area_sq_miles,
    coalesce(g.place_id, g.town_id, merged.jurisdiction_id, c.jurisdiction_id)::text as jurisdiction_id,
    c.jurisdiction_id::text                                  as county_jurisdiction_id
from areas a
left join governed g on g.geoid = a.geoid
left join j c on c.geoid = a.county_geoid and c.jurisdiction_category = 'county'
left join j merged on merged.jurisdiction_id = c.governing_jurisdiction_id and c.governing_basis = 'consolidated_city'
