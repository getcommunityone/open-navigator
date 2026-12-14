{%- set topic_limit = var('edition_topic_limit', 10) | int -%}
-- #3518: an edition lists at most edition_topic_limit ({{ topic_limit }}) topic lines, and its topic_count is never
-- below the lines it lists.
select e.jurisdiction_id, e.week_start, count(i.weekly_edition_item_id) as topic_lines, e.topic_count
from {{ ref('weekly_edition') }} as e
left join {{ ref('weekly_edition_item') }} as i
    on i.jurisdiction_id = e.jurisdiction_id and i.week_start = e.week_start and i.section = 'topics'
group by e.jurisdiction_id, e.week_start, e.topic_count
having count(i.weekly_edition_item_id) > {{ topic_limit }}
    or count(i.weekly_edition_item_id) > e.topic_count
