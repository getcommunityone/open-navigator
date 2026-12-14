-- #3511: a place's editions run every week from its first edition to its last, quiet weeks included: no gaps.
select jurisdiction_id
from {{ ref('weekly_edition') }}
group by jurisdiction_id
having count(*) <> ((max(week_start) - min(week_start)) / 7 + 1)
