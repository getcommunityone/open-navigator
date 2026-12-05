-- #1983: proposition_place_summary counts a public_balance reading only where the same (video, item, proposition) has a
-- public_presence reading saying the public spoke. Rows returned = places whose balance meetings outnumber the meetings
-- with such a presence reading for that proposition in that place, which can only happen if ungated rows were counted.
with spoke as (
    select r.jurisdiction_id, r.proposition_slug, count(distinct r.video_id) as meetings
    from {{ ref('proposition_meeting_reading') }} as r
    where r.axis = 'public_presence' and r.label in ('for_only', 'against_only', 'both_heard')
    group by 1, 2
)
select s.jurisdiction_id, s.proposition_slug, s.meetings_read, coalesce(p.meetings, 0) as spoke_meetings
from {{ ref('proposition_place_summary') }} as s
left join spoke as p on p.jurisdiction_id = s.jurisdiction_id and p.proposition_slug = s.proposition_slug
where s.axis = 'public_balance' and s.meetings_read > coalesce(p.meetings, 0)
