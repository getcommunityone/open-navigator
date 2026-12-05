{{ config(materialized='table', tags=['intermediate', 'news']) }}

/*
    The jurisdictions each news story is about (#1784), by the design's `gdelt_place` rule
    (web_docs/docs/development/news-podcast-linking-design.md, "How each link is made").
    Grain: one row per news_item_id and jurisdiction_id.

    Only GDELT place type 3 (a US city or county) with a US state in adm1 is read.
      * A county: GDELT's feature_id equals jurisdictions.ansicode, in the same state.
      * A city or town: GDELT's feature_id is the populated place, not the government, so it
        is matched by NAME inside the state and inside the county GDELT gives (adm2 = state code
        + 3-digit county FIPS; the city's county is jurisdiction_county_crosswalk.county_fips).
        The name is the jurisdiction's name without a trailing city/town/village/township/borough.
        A place that fits more than one jurisdiction in that county is dropped, never guessed.
    named_in_title: the headline has the place's name as whole words (a county: its full name,
    "Cook County"; a city: the name). Several places of one story that reach the same jurisdiction
    collapse to one row; named_in_title is true if any of them is named.
*/

with places as (
    select
        s.news_item_id,
        s.title,
        p.value ->> 'feature_id'                              as feature_id,
        btrim(split_part(p.value ->> 'name', ',', 1))         as place_name,
        case when p.value ->> 'adm1' ~ '^US[A-Z]{2}$' then right(p.value ->> 'adm1', 2) end as place_state_code,
        nullif(right(p.value ->> 'adm2', 3), '')              as county_fips3
    from {{ ref('stg_news_item') }} as s
    cross join lateral jsonb_array_elements(s.places) as p(value)
    where p.value ->> 'type' = '3'
),

county_hits as (
    select
        p.news_item_id,
        j.jurisdiction_id,
        p.title ~* ('\m' || regexp_replace(j.name, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') || '\M') as named_in_title
    from places as p
    join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_type = 'county'
        and j.state_code = p.place_state_code
        and j.ansicode = p.feature_id
),

city_candidates as (
    select
        p.news_item_id,
        p.feature_id,
        p.place_name,
        p.title,
        j.jurisdiction_id
    from places as p
    join {{ ref('jurisdiction_county_crosswalk') }} as cw
        on cw.state_code = p.place_state_code
        and right(cw.county_fips, 3) = p.county_fips3
    join {{ ref('jurisdictions') }} as j
        on j.geoid = cw.geoid
        and j.state_code = cw.state_code
        and j.jurisdiction_type in ('city', 'town')
        and lower(regexp_replace(j.name, '\s+(city|town|village|township|charter township|borough)$', '', 'i'))
          = lower(p.place_name)
),

city_hits as (
    select
        news_item_id,
        jurisdiction_id,
        title ~* ('\m' || regexp_replace(place_name, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') || '\M') as named_in_title
    from (
        select c.*, count(*) over (partition by c.news_item_id, c.feature_id) as fits
        from city_candidates as c
    ) as c
    where fits = 1
)

select
    news_item_id,
    jurisdiction_id,
    'gdelt_place'::text            as match_basis,
    bool_or(coalesce(named_in_title, false)) as named_in_title
from (
    select * from county_hits
    union all
    select * from city_hits
) as hits
group by news_item_id, jurisdiction_id
