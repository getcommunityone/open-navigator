-- #2672: topic_upcoming's build reaches a curated topic through its keywords (topic_query in topic_upcoming.sql); a
-- curated topic without one usable keyword can never get an upcoming meeting or agenda, and the home "Coming up" card
-- would stay empty for it for good. Every curated topic must have at least one keyword that makes a non-empty tsquery.
-- A topic that is meant to have none goes in the exclusion list below, with its reason.
with excluded as (
    -- add rows as: select '<topic slug>'::text as topic_slug, '<reason>'::text as reason
    select null::text as topic_slug, null::text as reason where false
),

curated as (
    select topic_id, query_id as topic_slug, keyword_stats
    from {{ ref('civicsearch_topic') }}
    where source = 'curated'
),

usable as (
    select distinct c.topic_id
    from curated as c
    cross join lateral jsonb_array_elements_text(
        case when jsonb_typeof(c.keyword_stats) = 'array' then c.keyword_stats else '[]'::jsonb end
    ) as kw(elem)
    where nullif(phraseto_tsquery('english', kw.elem)::text, '') is not null
)

select c.topic_id, c.topic_slug
from curated as c
where c.topic_id not in (select topic_id from usable)
  and c.topic_slug not in (select topic_slug from excluded)
