{{ config(
    materialized='table',
    tags=['gold', 'homelessness'],
    indexes=[{'columns': ['jurisdiction_id']}],
) }}

/*
    Which Continuum of Care covers each county, city and township (#2355).
    Grain: one row per (coc_code, jurisdiction_id). PK: both. FKs: continuum_of_care, jurisdictions.

    HUD's area polygons are laid over the Census 1:500k shapes. The two maps don't share edges exactly, so an overlap under
    5% of the place is an edge sliver and is left out. The CoC covering the most of a place is its main one, if it covers a
    quarter of it (on the coast the Census shape can run far past HUD's). HUD's map has gaps: some places are in no CoC, such
    as Dixie County, Florida, and those have no main one, never a neighbour's. A place can sit in another state's CoC:
    Russell County, Alabama is in the Columbus, Georgia one. States and school districts are not matched.
*/

with place as (
    select j.jurisdiction_id, b.geom, ST_Area(b.geom) as area
    from {{ ref('jurisdictions') }} as j
    inner join {{ ref('stg_census_boundary') }} as b
        on b.geoid = j.geoid
       and b.layer = case j.jurisdiction_category
               when 'county' then 'county'
               when 'municipality' then 'place'
               when 'township' then 'cousub'
           end
    where j.jurisdiction_category in ('county', 'municipality', 'township')
),

overlap as (
    select
        c.coc_code,
        p.jurisdiction_id,
        sum(
            case when ST_Covers(c.geom, p.geom) then p.area else ST_Area(ST_Intersection(c.geom, p.geom)) end
        ) / max(p.area) as share
    from place as p
    inner join {{ ref('int_continuum_of_care_area_piece') }} as c on ST_Intersects(c.geom, p.geom)
    group by c.coc_code, p.jurisdiction_id
),

ranked as (
    select
        *,
        row_number() over (partition by jurisdiction_id order by share desc, coc_code) = 1 and share >= 0.25 as is_main
    from overlap
    where share >= 0.05
)

select
    coc_code,
    jurisdiction_id::varchar             as jurisdiction_id,
    least(share, 1)::numeric(5, 4)       as share_of_place,
    is_main
from ranked
