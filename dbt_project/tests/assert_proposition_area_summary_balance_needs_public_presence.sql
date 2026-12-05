-- #1983 / #1988: a public_balance reading counts only where the same episode has public_presence of for_only,
-- against_only or both_heard. Any row returned is a (meeting, episode, proposition) the area summary would count
-- balance for although the public did not speak. Recomputes the gate from the readings, so it fails if the roll-up
-- stops applying it: an area's balance meetings read can never exceed the meetings that have such a presence reading.
with spoke as (
    select distinct video_id, proposition_slug
    from {{ ref('proposition_meeting_reading') }}
    where axis = 'public_presence' and label in ('for_only', 'against_only', 'both_heard')
),
nation_balance as (
    select proposition_slug, meetings_read
    from {{ ref('proposition_area_summary') }}
    where area_level = 'nation' and axis = 'public_balance'
),
allowed as (
    select proposition_slug, count(distinct video_id) as meetings from spoke group by 1
)
select b.proposition_slug, b.meetings_read, coalesce(a.meetings, 0) as meetings_with_public_presence
from nation_balance as b
left join allowed as a on a.proposition_slug = b.proposition_slug
where b.meetings_read > coalesce(a.meetings, 0)
