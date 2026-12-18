{{ config(materialized='view', tags=['intermediate', 'place_nickname']) }}

/*
    int_place_nickname__candidate (#4425, #4496): every Wikidata name a place may show, one row per
    (jurisdiction_id, nickname). Read by place_nickname_mention (how often the place's meetings say each one) and
    place_nickname (which one shows).

    - Names from stg_wikidata__place_nickname: nicknames (P1449) and the aliases that passed its filters.
    - A name a person hid (place_nickname_hidden) is left out.
    - Places only: a county joins on its 5-digit geoid, a city on its 7-digit Census place geoid.
    - A name two items give the same place is kept once: a nickname before an alias, a person's pick first.
*/

with nick as (
    select n.wikidata_id, n.nickname, n.name_kind, n.geoid, n.place_kind, a.approved_at
    from {{ ref('stg_wikidata__place_nickname') }} n
    left join {{ ref('place_nickname_approval') }} a
        on a.wikidata_id = n.wikidata_id
       and a.nickname = n.nickname
    where n.geoid is not null
      and not exists (
          select 1 from {{ ref('place_nickname_hidden') }} h
          where h.wikidata_id = n.wikidata_id and h.nickname = n.nickname
      )
),

place as (
    select jurisdiction_id, geoid, jurisdiction_category
    from {{ ref('jurisdictions') }}
    where jurisdiction_category in ('county', 'municipality')
)

select distinct on (p.jurisdiction_id, n.nickname)
    p.jurisdiction_id::text     as jurisdiction_id,
    n.nickname::text            as nickname,
    n.name_kind::text           as name_kind,
    n.wikidata_id::text         as wikidata_id,
    n.approved_at::timestamptz  as approved_at
from nick n
join place p
    on p.geoid = n.geoid
   and p.jurisdiction_category = case n.place_kind when 'county' then 'county' when 'city' then 'municipality' end
order by p.jurisdiction_id, n.nickname, n.approved_at nulls last, (n.name_kind = 'nickname') desc, n.wikidata_id
