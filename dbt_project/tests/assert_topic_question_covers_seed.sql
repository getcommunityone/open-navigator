-- #3077: every Pass 2 sub-question in the pass2_question seed lands in topic_question, under a curated topic. A seed row
-- whose topic_query_id matches no curated topic would drop out of the Question menu silently; this returns it.
select q.topic_query_id, q.proposition_slug
from {{ ref('pass2_question') }} as q
left join {{ ref('topic_question') }} as t on t.proposition_slug = q.proposition_slug
where t.proposition_slug is null
