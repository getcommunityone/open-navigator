{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_nickname'],
        contract={'enforced': true}
    )
}}

/*
    place_nickname (#4212, #4425): a place's nicknames from Wikidata (P1449), one row per jurisdiction. The front page
    and Our Town Weekly show `nickname` as "Around [nickname]"; place search matches any of `nicknames`. Served in
    public and read by GET /api/places/lookup and /api/search.

    - Every nickname Wikidata holds now (stg_wikidata__place_nickname). The owner decided on 2026-12-17 to show them
      without a person approving each one ("use any nick name you can find in wikidata"). Nothing is written by a model
      or filled in.
    - A nickname a person hid (place_nickname_hidden: a joke or an insult) is left out everywhere.
    - Which one shows: one a person picked in place_nickname_approval (the earliest pick), else the first in
      alphabetical order, so the choice is stable.
    - Places only: a county joins on its 5-digit geoid, a city on its 7-digit Census place geoid.
    - source_url is the Wikidata item of the nickname shown, so every nickname links to where it came from.
*/

with nick as (
    select n.wikidata_id, n.nickname, n.geoid, n.place_kind, a.approved_at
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
),

matched as (
    select p.jurisdiction_id, n.nickname, n.wikidata_id, n.approved_at
    from nick n
    join place p
        on p.geoid = n.geoid
       and p.jurisdiction_category = case n.place_kind when 'county' then 'county' when 'city' then 'municipality' end
),

shown as (
    select distinct on (jurisdiction_id) jurisdiction_id, nickname, wikidata_id, approved_at
    from matched
    order by jurisdiction_id, approved_at nulls last, nickname
),

every_name as (
    select jurisdiction_id, array_agg(distinct nickname order by nickname) as nicknames
    from matched
    group by jurisdiction_id
)

select
    s.jurisdiction_id::text                                          as jurisdiction_id,
    s.nickname::text                                                 as nickname,
    e.nicknames::text[]                                              as nicknames,
    ('https://www.wikidata.org/wiki/' || s.wikidata_id)::text        as source_url,
    s.approved_at::timestamptz                                       as approved_at
from shown s
join every_name e on e.jurisdiction_id = s.jurisdiction_id
