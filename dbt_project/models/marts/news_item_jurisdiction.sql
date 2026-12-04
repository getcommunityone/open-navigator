{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    The jurisdictions each news story is about (#1784). Grain: one row per news_item_id and
    jurisdiction_id. From int_news_item__place (rule gdelt_place); several bronze rows that share
    a URL land on the one news_item, so their links collapse to one row here.
    named_in_title: the headline names the place. Gold only for now.
*/

select
    md5(n.news_item_id || '|' || p.jurisdiction_id)::text   as news_item_jurisdiction_id,
    n.news_item_id::text                                    as news_item_id,
    p.jurisdiction_id::text                                 as jurisdiction_id,
    'gdelt_place'::text                                     as match_basis,
    bool_or(p.named_in_title)::boolean                      as named_in_title,
    max(j.state_code)::text                                 as state_code,
    max(j.state_name)::text                                 as state
from {{ ref('int_news_item__place') }} as p
join {{ ref('stg_news_item') }} as s on s.news_item_id = p.news_item_id
join {{ ref('news_item') }} as n on n.url = s.url
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
group by n.news_item_id, p.jurisdiction_id
