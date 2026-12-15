{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    The news links about a place on a topic (#3094). Grain: one row per jurisdiction_id, topic_slug and news_item_id.
    A link counts for a place when news_item_jurisdiction ties the story to it (rule gdelt_place), and for a topic when
    the story's title or URL says one of the topic's keywords (news_item.topic_query_ids, set by the GDELT loader from
    dbt_project/seeds/curated_topics.csv). Stories dated (story_at: published_at, else first seen) in the last 12
    months, as of the build. No model call, no summary.

    Every topic a story matched is kept; which topics are published (topic_activation.csv) is the API's filter, as for
    every other topic surface. Gold only: the API slice serves it through public (with the news gate) later.

    PK : (jurisdiction_id, topic_slug, news_item_id)
    FK : jurisdiction_id -> jurisdictions; news_item_id -> news_item
*/

select
    nij.jurisdiction_id::text           as jurisdiction_id,
    t.topic_slug::text                  as topic_slug,
    n.news_item_id::text                as news_item_id,
    n.title::text                       as title,
    n.publisher::text                   as publisher,
    n.story_at::timestamptz             as published_at,
    n.url::text                         as url,
    nij.named_in_title::boolean         as named_in_title,
    nij.state_code::text                as state_code,
    nij.state::text                     as state
from {{ ref('news_item_jurisdiction') }} as nij
join {{ ref('news_item') }} as n on n.news_item_id = nij.news_item_id
cross join lateral (
    select distinct nullif(btrim(q), '') as topic_slug
    from unnest(coalesce(n.topic_query_ids, array[]::text[])) as q
) as t
where t.topic_slug is not null
  and n.story_at >= now() - interval '12 months'
