{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_nickname'],
        contract={'enforced': true}
    )
}}

/*
    place_nickname (#4212): the one approved nickname a place page and its weekly edition show as "Around [nickname]",
    one row per jurisdiction. Served in public and read by GET /api/places/lookup.

    - Only a nickname Wikidata holds now (stg_wikidata__place_nickname) AND a person approved
      (place_nickname_approval). Nothing is written by a model or filled in.
    - Places only: a county joins on its 5-digit geoid, a city on its 7-digit Census place geoid.
    - Two approved for one place: the earliest approval wins, then the nickname in alphabetical order, so the choice
      is stable.
    - source_url is the Wikidata item, so every nickname links to where it came from.
*/

with approved as (
    select n.wikidata_id, n.nickname, n.geoid, n.place_kind, a.approved_at
    from {{ ref('stg_wikidata__place_nickname') }} n
    join {{ ref('place_nickname_approval') }} a
        on a.wikidata_id = n.wikidata_id
       and a.nickname = n.nickname
    where n.geoid is not null
),

place as (
    select jurisdiction_id, geoid, jurisdiction_category
    from {{ ref('jurisdictions') }}
    where jurisdiction_category in ('county', 'municipality')
),

matched as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id,
        a.nickname,
        a.wikidata_id,
        a.approved_at
    from approved a
    join place p
        on p.geoid = a.geoid
       and p.jurisdiction_category = case a.place_kind when 'county' then 'county' when 'city' then 'municipality' end
    order by p.jurisdiction_id, a.approved_at, a.nickname
)

select
    jurisdiction_id::text                                            as jurisdiction_id,
    nickname::text                                                   as nickname,
    ('https://www.wikidata.org/wiki/' || wikidata_id)::text          as source_url,
    approved_at::timestamptz                                         as approved_at
from matched
