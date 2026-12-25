{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'zip_lookup', 'special_districts'],
    indexes=[
      {'columns': ['zcta', 'jurisdiction_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ]
  )
}}

/*
#2928: for each ZIP (2020 ZCTA), the special districts whose boundary holds some of its 2020 population, and what share.

Grain: one row per zcta x jurisdiction_id.

Kept apart from zip_jurisdiction_overlap because the two answer differently. There, the governments of a layer divide a
ZIP's people between them, so a split can be asked about. Here a home is in several districts at once, or in none, so
shares don't add up to 1 and the reader is never asked to pick one (owner, 2026-12-09). A special district is also not in
`jurisdictions` (#2880), so the key points at special_districts.

A block counts as inside a district when its Census inside point is. Only the districts in special_district_boundary can
appear (part of CO, TX and WA), so a ZIP with no row means "no boundary on file", never "no special districts".
*/

with zip_totals as (
    -- Every block of the ZIP, in any state: a ZIP can cross a state line.
    select zcta, sum(population) as zip_population
    from {{ ref('stg_census__block_2020') }}
    where zcta in (select zcta from {{ ref('int_census_block_point_2020') }})
    group by zcta
),

pieces as materialized (
    -- Large districts cut into small pieces, so each point is tested against a short outline.
    select jurisdiction_id, ST_Subdivide(geom, 128) as geom
    from {{ ref('special_district_boundary') }}
),

inside as (
    -- distinct: a point on the cut between two pieces touches both.
    select distinct b.block_geoid, b.zcta, b.population, d.jurisdiction_id
    from pieces d
    join {{ ref('int_census_block_point_2020') }} b on ST_Intersects(d.geom, b.geom)
)

select
    i.zcta::varchar                                                         as zcta,
    i.jurisdiction_id::varchar                                              as jurisdiction_id,
    sum(i.population)::integer                                              as population,
    t.zip_population::integer                                               as zip_population,
    round(sum(i.population)::numeric / t.zip_population, 4)::numeric(5, 4)  as population_share,
    2020::integer                                                           as source_year
from inside i
join zip_totals t on t.zcta = i.zcta
group by i.zcta, i.jurisdiction_id, t.zip_population
