{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'zip_lookup'],
    indexes=[
      {'columns': ['zcta', 'layer', 'jurisdiction_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ]
  )
}}

/*
#2927: for each ZIP (2020 ZCTA), the share of its 2020 population inside each government, by layer, so a ZIP lookup
resolves without asking when one answer holds the ZIP's people and asks one question only when it splits
(owner, 2026-12-09).

Grain: one row per zcta x layer x jurisdiction_id. A county can be both the `county` row and the `place` row of a ZIP
(homes outside any city), so the layer is part of the key.

Layers:
  place           the most local general government: the incorporated place when it is a government, else the town or
                  township when it is one, else the city a county is merged with (Nashville, Louisville), else the county
                  (unincorporated). The Census block files give a county subdivision only in the 12 states where towns
                  and townships govern (CT ME MA MI MN NH NJ NY PA RI VT WI); elsewhere the county answers.
  county          the county. Connecticut's blocks carry its 2020 counties, which our jurisdictions replaced with the
                  2022 planning regions, so there a block takes the region of its town (town codes didn't change).
  school_district the unified school district, else the elementary district. A separate high school district is left out.
Special districts are in zip_special_district_overlap (#2928): a home is in several at once, so they don't divide a ZIP.
*/

with parts as (
    -- 8.2M blocks down to the distinct combinations, before any join.
    select
        zcta, state_fips, county_geoid, place_geoid, township_geoid, school_district_geoid,
        case when state_fips = '09' then state_fips || right(township_geoid, 5) else township_geoid end as township_key,
        sum(population) as population
    from {{ ref('stg_census__block_2020') }}
    where zcta is not null and population > 0
    group by 1, 2, 3, 4, 5, 6, 7
),

j as (
    select jurisdiction_id, geoid, jurisdiction_category, is_government, governing_jurisdiction_id, governing_basis
    from {{ ref('jurisdictions') }}
),

towns as (
    select
        jurisdiction_id, is_government,
        case when left(geoid, 2) = '09' then '09' || right(geoid, 5) else geoid end as township_key,
        left(geoid, 5)                                                             as county_geoid
    from j
    where jurisdiction_category = 'township'
      and right(geoid, 5) <> '00000'  -- "county subdivisions not defined": water, and not unique in Connecticut
),

assigned as (
    select
        b.zcta,
        b.population,
        jc.jurisdiction_id                                             as county_id,
        coalesce(jp.jurisdiction_id, jt.jurisdiction_id, merged.jurisdiction_id, jc.jurisdiction_id) as place_id,
        case
            when jp.jurisdiction_id is not null then 'incorporated_place'
            when jt.jurisdiction_id is not null then 'township'
            when merged.jurisdiction_id is not null then 'consolidated_city'
            else 'unincorporated'
        end                                                            as place_basis,
        js.jurisdiction_id                                             as school_id
    from parts b
    left join towns t_any on t_any.township_key = b.township_key
    left join towns jt on jt.township_key = b.township_key and jt.is_government
    left join j jc
        on jc.jurisdiction_category = 'county'
       and jc.geoid = case when b.state_fips = '09' then t_any.county_geoid else b.county_geoid end
    left join j merged on merged.jurisdiction_id = jc.governing_jurisdiction_id and jc.governing_basis = 'consolidated_city'
    left join j jp on jp.geoid = b.place_geoid and jp.jurisdiction_category = 'municipality' and jp.is_government
    left join j js on js.geoid = b.school_district_geoid and js.jurisdiction_category = 'school_district'
),

zip_totals as (
    select zcta, sum(population) as zip_population
    from parts
    group by zcta
),

layered as (
    select zcta, 'place' as layer, place_id as jurisdiction_id, min(place_basis) as place_basis,
           sum(population) as population
    from assigned where place_id is not null group by zcta, place_id
    union all
    select zcta, 'county', county_id, null, sum(population)
    from assigned where county_id is not null group by zcta, county_id
    union all
    select zcta, 'school_district', school_id, null, sum(population)
    from assigned where school_id is not null group by zcta, school_id
)

select
    l.zcta::varchar                                                    as zcta,
    l.layer::varchar                                                   as layer,
    l.jurisdiction_id::varchar                                         as jurisdiction_id,
    l.place_basis::varchar                                             as place_basis,
    l.population::integer                                              as population,
    t.zip_population::integer                                          as zip_population,
    round(l.population::numeric / t.zip_population, 4)::numeric(5, 4)   as population_share,
    2020::integer                                                      as source_year
from layered l
join zip_totals t using (zcta)
