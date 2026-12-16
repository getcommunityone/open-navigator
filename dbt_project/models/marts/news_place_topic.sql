{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    How many news links a place has on a topic (#3094). Grain: one row per jurisdiction_id and topic_slug, from
    news_place_topic_item (the last 12 months, as of the build). news_count is a size, never a trend: our news coverage
    grows with each GDELT pull, so counts are not compared across periods or places (CLAUDE.md "Trends Are Shares").

    PK : (jurisdiction_id, topic_slug)
    FK : jurisdiction_id -> jurisdictions
*/

select
    jurisdiction_id::text               as jurisdiction_id,
    topic_slug::text                    as topic_slug,
    count(*)::integer                   as news_count,
    max(published_at)::timestamptz      as latest_published_at,
    max(state_code)::text               as state_code,
    max(state)::text                    as state
from {{ ref('news_place_topic_item') }}
group by jurisdiction_id, topic_slug
