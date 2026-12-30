{#- The block group shapes can be absent on a fresh warehouse, as in census_block_group.sql. #}
{%- set has_shapes = adapter.get_relation(database=target.database, schema='bronze', identifier='bronze_census_block_group') if execute else true -%}
{{
    config(
        materialized='table',
        tags=['marts', 'event-extraction', 'geocode'],
        indexes=[{'columns': ['place_id', 'analysis_id']}],
        pre_hook=[
            "create table if not exists bronze.place_home_tract (event_place_id text primary key, tract_geoid text, looked_up_at timestamptz not null default now(), block_group_geoid text)",
            "alter table bronze.place_home_tract add column if not exists block_geoid text",
            "create table if not exists bronze.place_home_id (place_scope text not null, place_id text not null, home_id text not null unique, made_at timestamptz not null default now(), primary key (place_scope, place_id))",
            "insert into bronze.place_home_id (place_scope, place_id, home_id) select h.place_scope, h.place_id, 'place_home_' || translate(left(replace(gen_random_uuid()::text, '-', ''), 16), '0123456789', 'ghijklmnop') from (select distinct place_scope, place_id from {{ ref('stg_places__home_address') }} where is_home) as h on conflict do nothing"
        ],
        post_hook="{{ republish_home_views(['event_place_geocoded', 'event_decision_place', 'decision_place_label']) }}"
    )
}}

/*
    gold.event_place_home (#5560): is this extracted place a private home, and which area do we show instead?

    GRAIN: one row per event_place row. PK event_place_id. FK block_group_geoid -> census_block_group. PRIVATE: place_id is
    the address as a slug. Never add it to publish_public_serving.

    is_home is empty for text that starts with a number and may or may not be an address: nobody has checked it, so the
    public views leave it out. is_called_home says whether the record itself calls it a home, which is when the site may.

    Nothing in event_place, event_decision or bronze is changed for a home. The public views join this table and show a home
    as its home_id, its area_name and a point inside that area (macros/served_home_area.sql).

    home_id is random and made once, in bronze.place_home_id, which is only ever added to. Nobody can find it by hashing
    known addresses, and it has no digits. One address in one city has one id in every meeting.

    Owner's rule (#5636): the area is the home's Census block, named by the streets around it, only when the block has 10 or
    more homes and we can name those streets. Else it is the tract (about 4,000 people), named by its part of town and main
    roads. int_census__home_area holds both names. The pin is a point inside that area, the same one for every home shown by it.
    tract_area_name is always the tract's: a decision about homes in two blocks of one tract is said by it.

    The tract is the one ingestion.geocode.home_tracts found for the address, else the one that holds the point we had. It
    counts only when it is in the state recorded for the place; a match in another state is a wrong match, so that home has
    no area and no point. A block counts only inside that tract. block_geoid and block_group_geoid are never served.
*/

{#- The reading writes a state as a code or in full ("GA", "Georgia"). No recorded state means no match. #}
{%- set in_its_state = "upper(btrim(h.state_code)) in (c.state_code, upper(c.state))" %}

with places as (
    select distinct on (event_place_id) event_place_id, extracted_at, analysis_id, place_id
    from {{ ref('event_place') }}
    order by event_place_id, extracted_at desc
),

tracts as materialized (
    select distinct left(geoid, 11) as tract_geoid, state_code, state from {{ ref('census_block_group') }}
),

numbered as materialized (
    select h.event_place_id, h.is_home, h.is_called_home, h.house_number, h.street_word, i.home_id, h.state_code, c.tract_geoid, t.block_group_geoid,
           t.block_geoid
    from {{ ref('stg_places__home_address') }} as h
    left join bronze.place_home_id as i on h.is_home and i.place_scope = h.place_scope and i.place_id = h.place_id
    left join {{ source('bronze', 'place_home_tract') }} as t on h.is_home and t.event_place_id = h.event_place_id
    left join tracts as c on c.tract_geoid = t.tract_geoid and {{ in_its_state }}
),

-- no usable match for the address, but a point we already had: the block group that holds it
from_point as (
{%- if has_shapes %}
    select g.event_place_id, b.geoid
    from {{ ref('event_place_geocoded') }} as g
    cross join lateral (
        select s.geoid
        from {{ source('bronze', 'bronze_census_block_group') }} as s
        where st_contains(s.geom, st_setsrid(st_makepoint(g.longitude, g.latitude), 4326))
        order by s.vintage desc, s.geoid
        limit 1
    ) as b
    where g.event_place_id in (select n.event_place_id from numbered as n where n.is_home and n.tract_geoid is null)
      and g.latitude is not null and g.longitude is not null
{%- else %}
    select null::text as event_place_id, null::text as geoid where false
{%- endif %}
),

located as materialized (
    select h.event_place_id, c.tract_geoid, case when h.tract_geoid is null then f.geoid else h.block_group_geoid end as block_group_geoid,
           case when left(h.block_geoid, 11) = h.tract_geoid then h.block_geoid end as block_geoid
    from numbered as h
    left join from_point as f on f.event_place_id = h.event_place_id
    join tracts as c on c.tract_geoid = coalesce(h.tract_geoid, left(f.geoid, 11)) and {{ in_its_state }}
),

-- one point inside each tract in use: on the surface of its block groups joined together, so never outside it
tract_points as (
{%- if has_shapes %}
    select x.tract_geoid, st_y(x.point) as latitude, st_x(x.point) as longitude
    from (
        select left(s.geoid, 11) as tract_geoid, st_pointonsurface(st_union(s.geom)) as point
        from {{ source('bronze', 'bronze_census_block_group') }} as s
        where s.vintage = (select max(v.vintage) from {{ source('bronze', 'bronze_census_block_group') }} as v)
          and left(s.geoid, 11) in (select l.tract_geoid from located as l)
        group by 1
    ) as x
{%- else %}
    select null::text as tract_geoid, null::double precision as latitude, null::double precision as longitude where false
{%- endif %}
)

select
    p.event_place_id::text                      as event_place_id,
    p.extracted_at::timestamp                   as extracted_at,
    p.analysis_id::integer                      as analysis_id,
    p.place_id::text                            as place_id,
    case when n.event_place_id is null then false else n.is_home end::boolean as is_home,
    coalesce(n.is_home and n.is_called_home, false)::boolean as is_called_home,
    n.home_id::text                             as home_id,
    case when n.is_home is not null then n.house_number end::text as house_number,
    case when n.is_home is not null then n.street_word end::text as street_word,
    l.tract_geoid::text                         as tract_geoid,
    b.geoid::text                               as block_group_geoid,
    coalesce(k.area_name, a.area_name, {{ home_area_name('l.tract_geoid') }})::text as area_name,
    case when k.area_geoid is null then c.latitude else k.latitude end::double precision   as latitude,
    case when k.area_geoid is null then c.longitude else k.longitude end::double precision as longitude,
    l.block_geoid::text                         as block_geoid,
    coalesce(a.area_name, {{ home_area_name('l.tract_geoid') }})::text as tract_area_name
from places as p
left join numbered as n on n.event_place_id = p.event_place_id
left join located as l on l.event_place_id = p.event_place_id
left join {{ ref('census_block_group') }} as b on b.geoid = l.block_group_geoid
left join tract_points as c on c.tract_geoid = l.tract_geoid
left join {{ ref('int_census__home_area') }} as k on k.area_geoid = l.block_geoid and k.area_kind = 'block'
left join {{ ref('int_census__home_area') }} as a on a.area_geoid = l.tract_geoid and a.area_kind = 'tract'
