{{ config(materialized='ephemeral', tags=['intermediate', 'census', 'geocode']) }}

/*
    int_census__block_street_name (#5636, #6098): the streets we can name around each block of 10 or more homes.

    GRAIN: one row per block and street, with the share of the block's outline it runs along. rank 1 is the longest. A street on
    less than 5% of the outline is left out. Creeks, rail lines, alleys and unnamed roads count in the outline and are never named.
*/

with streets as (
    select s.block_geoid, {{ street_base_name('n.name') }} as base_name, s.meters / b.outline_meters as share, n.name
    from {{ source('bronze', 'bronze_census_block_street_2020') }} as s
    join {{ source('bronze', 'bronze_census_block_outline_2020') }} as b on b.block_geoid = s.block_geoid and b.housing_units >= 10
    cross join lateral (select regexp_replace(s.street_name, '^(I|US|CR|SR)- ', '\1-') as name) as n
    where s.road_class in ('S1100', 'S1200', 'S1400') and n.name ~ '[A-Za-z]{2}|^I-\d' and n.name !~* '\m(alley|aly|driveway|drwy)\M'
)

select block_geoid, {{ street_shown_name('name', 'base_name', 'share') }} as name, sum(share) as share,
       row_number() over (partition by block_geoid order by sum(share) desc, base_name) as rank
from streets
group by block_geoid, base_name
having sum(share) >= 0.05
