{%- set launch_week = var('weekly_edition_launch_week', '2026-12-07') -%}
-- #3511, #3518: quiet editions start at the launch week (var weekly_edition_launch_week, {{ launch_week }}).
-- Fails on:
--   - a gap in a place's editions from the launch week on (every week from then is published, quiet or not);
--   - a place with editions before the launch week whose editions stop short of it, or skip it;
--   - a quiet edition before the launch week (back then only weeks with a recorded meeting get one).
with launch as (
    select date_trunc('week', '{{ launch_week }}'::date)::date as week_start
)

select e.jurisdiction_id, 'gap from the launch week on' as problem
from {{ ref('weekly_edition') }} as e
cross join launch as l
where e.week_start >= l.week_start
group by e.jurisdiction_id
having count(*) <> ((max(e.week_start) - min(e.week_start)) / 7 + 1)

union all

select e.jurisdiction_id, 'no edition in the launch week'
from {{ ref('weekly_edition') }} as e
cross join launch as l
group by e.jurisdiction_id, l.week_start
having min(e.week_start) < l.week_start
   and max(e.week_start) > l.week_start
   and not bool_or(e.week_start = l.week_start)

union all

select e.jurisdiction_id, 'quiet edition before the launch week'
from {{ ref('weekly_edition') }} as e
cross join launch as l
where e.is_quiet and e.week_start < l.week_start
group by e.jurisdiction_id
