{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'special_districts'],
    indexes=[
      {'columns': ['jurisdiction_id'], 'unique': True},
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['geom'], 'type': 'gist'}
    ]
  )
}}

/*
#2928 (epic #2870): special-district service-area boundary polygons matched to Census special_districts.

Grain: one row per jurisdiction_id.
PK   : jurisdiction_id
FK   : jurisdiction_id -> special_districts

Match order (conservative 1:1 only — ambiguous ties are excluded rather than guessed):
  1. exact_name_and_county      — unique normalized name within state AND intersects Census mailing county.
  2. exact_name_state_unique    — unique normalized name within state; mailing county did not intersect
                                  (e.g. management firm or law-firm mailing address in a neighboring county).
  3. name_disambiguated_by_county — duplicate normalized name within state, uniquely resolved 1:1 by
                                    intersecting the district's Census mailing county polygon.

Note: NOT tagged 'serving' yet — stays local until additional priority states (WA, TX) and
zip_jurisdiction_overlap (#2927) integration are verified.
*/

with county_geom as materialized (
    select
        j.jurisdiction_id,
        ST_Transform(cb.geom, 4269) as geom
    from {{ ref('jurisdictions') }} as j
    inner join {{ ref('stg_census_boundary') }} as cb
        on cb.layer = 'county'
       and cb.geoid = j.geoid
    where j.jurisdiction_category = 'county'
),

norm_boundary as (
    select
        b.source,
        b.source_feature_id,
        b.state_code,
        b.district_name,
        b.source_url,
        b.geom,
        trim(regexp_replace(
            regexp_replace(
                regexp_replace(
                    regexp_replace(
                        regexp_replace(
                            regexp_replace(
                                regexp_replace(
                                    replace(lower(trim(b.district_name)), '&', ' and '),
                                    '(?:\m(?:no|number)\s*\.?|#)\s*(\d+)\M', ' \1 ', 'g'
                                ),
                                '\mmetropolitan\M', 'metro', 'g'
                            ),
                            '\mpark\s+and\s+rec(?:reation)?\M', 'park rec', 'g'
                        ),
                        '\mwater\s+and\s+san(?:itation)?\M', 'water san', 'g'
                    ),
                    '\mfire\s+protection\M', 'fire', 'g'
                ),
                '\mdist\.?\M', 'district', 'g'
            ),
            '[^a-z0-9]+', ' ', 'g'
        )) as norm_name
    from {{ source('bronze', 'bronze_special_district_boundary') }} as b
    where b.district_name is not null
      and b.geom is not null
),

norm_census as (
    select
        d.jurisdiction_id,
        d.state_code,
        d.county_jurisdiction_id,
        trim(regexp_replace(
            regexp_replace(
                regexp_replace(
                    regexp_replace(
                        regexp_replace(
                            regexp_replace(
                                regexp_replace(
                                    replace(lower(trim(regexp_replace(d.census_name, '^\([^)]*\)\s*', ''))), '&', ' and '),
                                    '(?:\m(?:no|number)\s*\.?|#)\s*(\d+)\M', ' \1 ', 'g'
                                ),
                                '\mmetropolitan\M', 'metro', 'g'
                            ),
                            '\mpark\s+and\s+rec(?:reation)?\M', 'park rec', 'g'
                        ),
                        '\mwater\s+and\s+san(?:itation)?\M', 'water san', 'g'
                    ),
                    '\mfire\s+protection\M', 'fire', 'g'
                ),
                '\mdist\.?\M', 'district', 'g'
            ),
            '[^a-z0-9]+', ' ', 'g'
        )) as norm_name
    from {{ ref('special_districts') }} as d
    where d.census_name is not null
),

pairs as (
    select
        c.jurisdiction_id,
        b.source,
        b.source_feature_id,
        c.state_code,
        b.district_name,
        b.source_url,
        b.geom,
        coalesce(ST_Intersects(b.geom, cg.geom), false) as in_county,
        count(*) over (partition by c.jurisdiction_id) as c_deg,
        count(*) over (partition by b.source, b.source_feature_id) as b_deg
    from norm_census as c
    inner join norm_boundary as b
        on b.state_code = c.state_code
       and b.norm_name = c.norm_name
       and c.norm_name <> ''
    left join county_geom as cg
        on cg.jurisdiction_id = c.county_jurisdiction_id
),

scored as (
    select
        *,
        count(*) filter (where in_county) over (partition by jurisdiction_id) as c_in_county,
        count(*) filter (where in_county) over (partition by source, source_feature_id) as b_in_county
    from pairs
)

select
    jurisdiction_id::varchar                             as jurisdiction_id,
    source::text                                         as source,
    source_feature_id::text                              as source_feature_id,
    state_code::varchar                                  as state_code,
    district_name::text                                  as district_name,
    source_url::text                                     as source_url,
    case
        when c_deg = 1 and b_deg = 1 and in_county then 'exact_name_and_county'
        when c_deg = 1 and b_deg = 1 then 'exact_name_state_unique'
        else 'name_disambiguated_by_county'
    end::text                                            as match_method,
    geom::geometry(MultiPolygon, 4269)                   as geom
from scored
where (c_deg = 1 and b_deg = 1)
   or (in_county and c_in_county = 1 and b_in_county = 1)
