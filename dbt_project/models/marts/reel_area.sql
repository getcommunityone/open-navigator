{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'serving', 'clips', 'reels', 'places'],
    contract={'enforced': true},
    indexes=[{'columns': ['level', 'area_key']}, {'columns': ['reel_id']}]
) }}

/*
    The areas each decision clip is about, for "My block" in Reels (#5841).
    GRAIN: one row per clip, level and area. PK: reel_area_id. FK: reel_id -> reel.

    level is block, block_group, tract or zip. area_key stands for the area's code (macros/reel_area_key.sql). It is an
    index value, not a way to hide anything: the rule for homes below is what protects them (tests/reel_area_homes.sql).

    Where a decision's places come from:
      homes          event_place_home. A home counts for its block, and the few blocks around it, only where the site already
                     names that block (10 or more homes in it, #5636). Any other home counts from its tract up.
      other places   event_place with a point of its own: an address or a facility, never a road, a district or a whole town.
      said places    meeting_place_tract, without private homes: a home somebody mentions is not what was decided.
    A numbered address nobody has checked is left out: it may be a home. The ZIP is the block's, and the tract's main one.
*/

with clips as (
    select distinct on (d.event_decision_id)
        r.reel_id, r.state_code, d.event_decision_id, d.analysis_id, d.primary_place_id, d.place_refs
    from {{ ref('reel') }} as r
    join {{ ref('event_decision') }} as d on d.event_decision_id = r.event_decision_id
    order by d.event_decision_id, d.extracted_at desc
),

named as (
    select reel_id, state_code, analysis_id, primary_place_id as place_id from clips where primary_place_id is not null
    union
    select c.reel_id, c.state_code, c.analysis_id, x.place_id
    from clips as c
    cross join lateral jsonb_array_elements_text(
        case when jsonb_typeof(c.place_refs) = 'array' then c.place_refs else '[]'::jsonb end
    ) as x(place_id)
),

homes as (
    select n.reel_id, h.tract_geoid,
        case when h.area_name is distinct from h.tract_area_name then h.block_geoid end as block_geoid
    from named as n
    join {{ ref('event_place_home') }} as h on h.analysis_id = n.analysis_id and h.place_id = n.place_id
    where h.is_home and h.tract_geoid is not null
),

points as (
    select distinct n.reel_id, n.state_code, e.latitude, e.longitude
    from named as n
    join {{ ref('event_place_geocoded') }} as e on e.analysis_id = n.analysis_id and e.place_id = n.place_id
    left join {{ ref('event_place_home') }} as h on h.event_place_id = e.event_place_id
    where e.latitude is not null and e.longitude is not null
      and e.place_type in ('street_address', 'facility', 'campus', 'school', 'park', 'intersection')
      and (h.is_home = false or (h.is_home is null and n.place_id !~ '\d'))
),

public_places as (
    select p.reel_id, left(b.geoid, 11) as tract_geoid, b.geoid as block_group_geoid, null::text as block_geoid
    from points as p
    join lateral (
        select g.geoid from {{ source('bronze', 'bronze_census_block_group') }} as g
        where st_contains(g.geom, st_setsrid(st_makepoint(p.longitude, p.latitude), 4326)) and g.state_code = p.state_code
        order by g.vintage desc
        limit 1
    ) as b on true
    union
    select c.reel_id, m.tract_geoid, m.block_group_geoid, m.block_geoid
    from {{ ref('meeting_place_tract') }} as m
    join clips as c on c.event_decision_id = m.event_decision_id
    where not m.is_private_home and m.tract_geoid is not null
),

areas as (
    select reel_id, tract_geoid, left(block_geoid, 12) as block_group_geoid, block_geoid from homes
    union
    select reel_id, tract_geoid, block_group_geoid, block_geoid from public_places
),

levels as (
    select reel_id, 'block' as level, {{ reel_area_key('block', 'block_geoid') }} as area_key from areas where block_geoid is not null
    union
    select reel_id, 'block_group', {{ reel_area_key('block_group', 'block_group_geoid') }} from areas where block_group_geoid is not null
    union
    select reel_id, 'tract', {{ reel_area_key('tract', 'tract_geoid') }} from areas
    union
    select a.reel_id, 'zip', {{ reel_area_key('zip', 'z.zip') }}
    from areas as a join {{ ref('census_tract_zip') }} as z on z.tract_geoid = a.tract_geoid
    union
    select a.reel_id, 'zip', {{ reel_area_key('zip', 'b.zcta') }}
    from areas as a join {{ ref('stg_census__block_2020') }} as b on b.block_geoid = a.block_geoid
    where b.zcta is not null
)

select
    md5(reel_id || '|' || level || '|' || area_key)::text as reel_area_id,
    reel_id::text                                         as reel_id,
    level::text                                           as level,
    area_key::text                                        as area_key
from levels
