-- #3511: every edition line belongs to a stored edition (the composite FK to weekly_edition, checked as data too).
select i.weekly_edition_item_id
from {{ ref('weekly_edition_item') }} as i
left join {{ ref('weekly_edition') }} as e on e.jurisdiction_id = i.jurisdiction_id and e.week_start = i.week_start
where e.jurisdiction_id is null
