-- #3511: a quiet week still has an edition, with is_quiet true, no meetings counted and no meeting lines
-- (weekly-edition-design.md, "Quiet week"). Fails on a quiet edition that lists or counts a meeting, and on a
-- non-quiet edition with no meeting counted.
select e.jurisdiction_id, e.week_start, 'quiet edition has a meeting line' as problem
from {{ ref('weekly_edition') }} as e
where e.is_quiet
  and exists (
      select 1 from {{ ref('weekly_edition_item') }} as i
      where i.jurisdiction_id = e.jurisdiction_id and i.week_start = e.week_start and i.section = 'meetings'
  )
union all
select e.jurisdiction_id, e.week_start, 'quiet flag disagrees with meeting_count'
from {{ ref('weekly_edition') }} as e
where e.is_quiet <> (e.meeting_count = 0)
