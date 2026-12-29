-- #5603: no served story comes from a website in news_excluded_source (a hate site, or the outlet of one side of a question),
-- by its link or by its publisher. A row here is a failure.
select s.news_story_id, s.topic_slug, x.host, x.reason_kind
from {{ ref('news_story') }} as s
join {{ ref('news_excluded_source') }} as x
    on s.url ~* ('^https?://([^/]*\.)?' || replace(x.host, '.', '\.') || '(:[0-9]+)?(/|$)')
    or lower(trim(s.publisher)) in (x.host, 'www.' || x.host, lower(x.publisher_name))
