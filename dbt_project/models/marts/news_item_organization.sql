{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    Companies and other organizations linked to news items (#5009).
    Grain: one row per news_item_id and org_name_norm.
    Unnests GDELT/feed-extracted `organizations` (jsonb) from `stg_news_item`, joins through URL to `news_item`,
    and matches normalized names to `mdm_organization` (preferring an org in the same state as `news_item_jurisdiction`).
*/

with extracted as (
    select distinct
        n.news_item_id,
        btrim(o.org_raw) as org_name_raw,
        trim(regexp_replace(lower(o.org_raw), '[^a-z0-9]+', ' ', 'g')) as org_name_norm
    from {{ ref('news_item') }} as n
    join {{ ref('stg_news_item') }} as s on s.url = n.url
    cross join lateral jsonb_array_elements_text(s.organizations) as o(org_raw)
    where s.organizations is not null
      and jsonb_typeof(s.organizations) = 'array'
      and length(trim(regexp_replace(lower(o.org_raw), '[^a-z0-9]+', ' ', 'g'))) >= 3
),

story_states as (
    select distinct news_item_id, state_code
    from {{ ref('news_item_jurisdiction') }}
    where state_code is not null
),

mdm_ranked as (
    select
        e.news_item_id,
        e.org_name_norm,
        e.org_name_raw,
        m.master_org_id,
        m.org_name as mdm_org_name,
        m.org_type,
        m.state_code,
        case
            when ss.state_code is not null and m.state_code = ss.state_code then 1
            else 2
        end as state_rank,
        coalesce(m.n_sources, 0) as n_sources
    from extracted as e
    left join story_states as ss on ss.news_item_id = e.news_item_id
    left join {{ ref('mdm_organization') }} as m
      on m.org_name_norm = e.org_name_norm
)

select distinct on (news_item_id, org_name_norm)
    md5(news_item_id || '|' || org_name_norm)::text as news_item_organization_id,
    news_item_id::text                              as news_item_id,
    org_name_norm::text                             as org_name_norm,
    coalesce(mdm_org_name, org_name_raw)::text      as org_name,
    master_org_id::text                             as master_org_id,
    org_type::text                                  as org_type,
    state_code::text                                as state_code,
    (master_org_id is not null)::boolean            as matched_in_mdm
from mdm_ranked
order by news_item_id, org_name_norm, state_rank, n_sources desc, master_org_id nulls last
