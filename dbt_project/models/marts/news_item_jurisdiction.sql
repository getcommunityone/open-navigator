{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    The jurisdictions each news story is about (#1784). Grain: one row per news_item_id and
    jurisdiction_id. Two rules:
      gdelt_place  a place GDELT found in the story (int_news_item__place).
      outlet_home  the story came from an Internet Archive local news site (source ia_local_news, #4896) and that
                   site serves one city or town (int_ia_local_news_site__place); named_in_title is true when the
                   headline has the place's name as whole words. Not linked when the headline names another state and not
                   the place itself (headline_names_other_state, #5243): an Atlanta site's Florida story is not Atlanta's.
    Several bronze rows that share a URL land on the one news_item, so their links collapse to one row here; a
    story both rules reach keeps gdelt_place. named_in_title: the headline names the place. Gold only for now.
*/

with outlet_links as (
    select
        s.news_item_id,
        sp.jurisdiction_id,
        'outlet_home'::text as match_basis,
        coalesce(s.title ~* ('\m' || regexp_replace(
            regexp_replace(j.name, '\s+(city|town|village|township|charter township|borough)$', '', 'i'),
            '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') || '\M'), false) as named_in_title,
        {{ headline_names_other_state('s.title', 'j.state_code') }} as names_other_state
    from {{ ref('stg_news_item') }} as s
    join {{ ref('int_ia_local_news_site__place') }} as sp on sp.site_key = s.outlet_key
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = sp.jurisdiction_id
    where s.source = 'ia_local_news'
),

links as (
    select p.news_item_id, p.jurisdiction_id, 'gdelt_place'::text as match_basis, p.named_in_title
    from {{ ref('int_news_item__place') }} as p

    union all

    select o.news_item_id, o.jurisdiction_id, o.match_basis, o.named_in_title
    from outlet_links as o
    where o.named_in_title or not o.names_other_state
)

select
    md5(n.news_item_id || '|' || p.jurisdiction_id)::text   as news_item_jurisdiction_id,
    n.news_item_id::text                                    as news_item_id,
    p.jurisdiction_id::text                                 as jurisdiction_id,
    min(p.match_basis)::text                                as match_basis,
    bool_or(p.named_in_title)::boolean                      as named_in_title,
    max(j.state_code)::text                                 as state_code,
    max(j.state_name)::text                                 as state
from links as p
join {{ ref('stg_news_item') }} as s on s.news_item_id = p.news_item_id
join {{ ref('news_item') }} as n on n.url = s.url
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
group by n.news_item_id, p.jurisdiction_id
