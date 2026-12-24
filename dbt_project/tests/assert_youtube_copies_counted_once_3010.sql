-- #3010: two YouTube videos of one government within 3 days that share 90% or more of the shorter one's words are one
-- meeting. Fails when both still count, each under its own meeting_key. Pairs under 30 shared runs (about a minute or two
-- of speech) are too short to prove anything and are left out, as in int_meeting_copy__youtube.

select p.short_id, p.long_id, p.score, p.shared_runs, a.meeting_key as short_key, b.meeting_key as long_key
from {{ ref('int_meeting_copy__youtube_overlap') }} as p
join {{ ref('meeting_source_map') }} as a on a.source_id = p.short_id
join {{ ref('meeting_source_map') }} as b on b.source_id = p.long_id
where p.score >= 0.90
  and p.shared_runs >= 30
  and a.jurisdiction_id = b.jurisdiction_id
  and abs(a.source_meeting_date - b.source_meeting_date) <= 3
  and a.meeting_key <> b.meeting_key
