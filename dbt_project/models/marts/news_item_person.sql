{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    Public leaders named in news headlines (#5009).
    Grain: one row per news_item_id and person_id.
    Privacy (AGENTS.md): matches ONLY against `person_government` (elected/appointed officials in their public role),
    never private residents. Requires the story's jurisdiction or state from `news_item_jurisdiction` so two people
    with the same name in different states do not cross-match.
*/

with story_scope as (
    select
        n.news_item_id,
        n.title,
        lower(n.title) as title_lc,
        nj.jurisdiction_id,
        nj.state_code
    from {{ ref('news_item') }} as n
    join {{ ref('news_item_jurisdiction') }} as nj on nj.news_item_id = n.news_item_id
    where nullif(trim(n.title), '') is not null
      and nj.state_code is not null
),

leaders as (
    select
        p.person_id,
        p.master_person_id,
        btrim(regexp_replace(p.full_name, '\s+', ' ', 'g')) as full_name,
        lower(btrim(regexp_replace(p.full_name, '\s+', ' ', 'g'))) as full_name_lc,
        p.title as office_title,
        p.jurisdiction_id,
        p.state_code
    from {{ ref('person_government') }} as p
    where nullif(trim(p.full_name), '') is not null
      and p.state_code is not null
      and position(' ' in btrim(p.full_name)) > 0
      and length(btrim(p.full_name)) >= 6
),

matches as (
    select
        s.news_item_id,
        l.person_id,
        l.master_person_id,
        l.full_name,
        l.office_title,
        l.jurisdiction_id,
        l.state_code,
        case
            when l.jurisdiction_id is not null and l.jurisdiction_id = s.jurisdiction_id
                then 'jurisdiction_and_name'
            else 'state_and_name'
        end as match_basis,
        case
            when l.jurisdiction_id is not null and l.jurisdiction_id = s.jurisdiction_id
                then 1
            else 2
        end as match_rank
    from story_scope as s
    join leaders as l
      on l.state_code = s.state_code
     and position(l.full_name_lc in s.title_lc) > 0
     and s.title_lc ~ ('\m' || regexp_replace(l.full_name_lc, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') || '\M')
)

select distinct on (news_item_id, person_id)
    md5(news_item_id || '|' || person_id)::text as news_item_person_id,
    news_item_id::text                          as news_item_id,
    person_id::text                             as person_id,
    master_person_id::text                      as master_person_id,
    full_name::text                             as full_name,
    office_title::text                          as office_title,
    jurisdiction_id::text                       as jurisdiction_id,
    state_code::text                            as state_code,
    match_basis::text                           as match_basis
from matches
order by news_item_id, person_id, match_rank
