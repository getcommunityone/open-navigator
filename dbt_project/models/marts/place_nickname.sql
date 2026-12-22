{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_nickname'],
        contract={'enforced': true}
    )
}}

/*
    place_nickname (#4212, #4425, #4496): a place's names from Wikidata, one row per jurisdiction. The front page and
    Our Town Weekly show `nickname` as "Around [nickname]"; place search matches any of `nicknames`. Served in public
    and read by GET /api/places/lookup and /api/search.

    - Every name Wikidata holds now: nicknames (P1449) and English "also known as" names, less the forms that aren't
      nicknames and the ones a person hid (int_place_nickname__candidate). The owner decided on 2026-12-17 to show
      them without a person approving each one ("use any nick name you can find in wikidata"), most common first.
      Nothing is written by a model or filled in.
    - Order, and so which one shows: one a person picked in place_nickname_approval (the earliest pick), then the
      one the place's own meetings say most (place_nickname_mention), then a nickname before an alias, then
      alphabetical, so the choice is stable.
    - source_url is the Wikidata item of the name shown, so every name links to where it came from.
*/

with ranked as (
    select
        c.jurisdiction_id, c.nickname, c.wikidata_id, c.approved_at,
        row_number() over (
            partition by c.jurisdiction_id
            order by c.approved_at nulls last, coalesce(m.mention_count, 0) desc,
                     (c.name_kind = 'nickname') desc, c.nickname
        ) as name_rank
    from {{ ref('int_place_nickname__candidate') }} c
    left join {{ ref('place_nickname_mention') }} m
        on m.jurisdiction_id = c.jurisdiction_id
       and m.nickname = c.nickname
),

every_name as (
    select jurisdiction_id, array_agg(nickname order by name_rank) as nicknames
    from ranked
    group by jurisdiction_id
)

select
    s.jurisdiction_id::text                                          as jurisdiction_id,
    s.nickname::text                                                 as nickname,
    e.nicknames::text[]                                              as nicknames,
    ('https://www.wikidata.org/wiki/' || s.wikidata_id)::text        as source_url,
    s.approved_at::timestamptz                                       as approved_at
from ranked s
join every_name e on e.jurisdiction_id = s.jurisdiction_id
where s.name_rank = 1
