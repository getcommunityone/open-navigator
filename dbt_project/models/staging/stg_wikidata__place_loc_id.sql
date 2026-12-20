{{ config(materialized='view', tags=['staging', 'wikidata', 'place_loc_name']) }}

/*
    stg_wikidata__place_loc_id (#4756): the Library of Congress name authority IDs each Wikidata item held in its
    last answer. An ID seen in an earlier answer but not the last one was removed from Wikidata and drops out here;
    bronze keeps it. geoid: the same rule as stg_wikidata__place_nickname (5 digits for a county, 7 for a city).
*/

select
    i.wikidata_id,
    btrim(i.loc_id)                                                         as loc_id,
    nullif(btrim(i.named_as), '')                                           as named_as,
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
from {{ source('bronze', 'bronze_wikidata_place_loc_id') }} i
join {{ source('bronze', 'bronze_wikidata_place_loc_id_check') }} c
    on c.wikidata_id = i.wikidata_id
   and c.fetched_at = i.fetched_at
where nullif(btrim(i.loc_id), '') is not null
