{{ config(materialized='view', tags=['staging', 'wikidata', 'place_nickname']) }}

/*
    stg_wikidata__place_nickname (#4212): the nicknames each Wikidata item held in its last answer. A nickname seen
    in an earlier answer but not the last one was removed from Wikidata and drops out here; bronze keeps it.
    geoid: the same rule as stg_wikidata__place_image (5 digits for a county, 7 for a city).
*/

select
    n.wikidata_id,
    btrim(n.nickname)                                                       as nickname,
    upper(nullif(btrim(c.state_code), ''))::varchar(2)                      as state_code,
    c.jurisdiction_type                                                     as place_kind,
    case
        when c.jurisdiction_type = 'county'
             and regexp_replace(coalesce(c.fips_code, ''), '\D', '', 'g') ~ '^\d{5}$'
            then regexp_replace(c.fips_code, '\D', '', 'g')
        when c.jurisdiction_type = 'city'
             and regexp_replace(coalesce(c.fips_code, ''), '\D', '', 'g') ~ '^\d{7}$'
            then regexp_replace(c.fips_code, '\D', '', 'g')
    end::varchar(7)                                                         as geoid,
    c.fetched_at
from {{ source('bronze', 'bronze_wikidata_place_nickname') }} n
join {{ source('bronze', 'bronze_wikidata_place_nickname_check') }} c
    on c.wikidata_id = n.wikidata_id
   and c.fetched_at = n.fetched_at
where nullif(btrim(n.nickname), '') is not null
