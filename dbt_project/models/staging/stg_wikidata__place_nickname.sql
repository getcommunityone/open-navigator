{{ config(materialized='view', tags=['staging', 'wikidata', 'place_nickname']) }}

/*
    stg_wikidata__place_nickname (#4212, #4496): the names each Wikidata item held in its last answer. A name seen
    in an earlier answer but not the last one was removed from Wikidata and drops out here; bronze keeps it.
    geoid: the same rule as stg_wikidata__place_image (5 digits for a county, 7 for a city).

    name_kind: 'nickname' (P1449) or 'alias' (an English "also known as" name). Aliases mix nicknames with forms that
    aren't, so an alias is left out when it is the place's own name or holds it ("Tuscaloosa, Alabama"), starts
    "City of" and the like, holds a comma or a digit, or is under 2 or over 40 characters. A nickname is kept as is.
*/

select
    n.wikidata_id,
    btrim(n.nickname)                                                       as nickname,
    n.name_kind,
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
  and (
      n.name_kind = 'nickname'
      or (
          length(btrim(n.nickname)) between 2 and 40
          and btrim(n.nickname) !~ '[,0-9]'
          and btrim(n.nickname) !~* '^(the )?(city|town|village|county|borough|township|parish|municipality) of '
          and coalesce(position(lower(nullif(btrim(c.item_label), '')) in lower(btrim(n.nickname))), 0) = 0
      )
  )
