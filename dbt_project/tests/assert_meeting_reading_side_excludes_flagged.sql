{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- A side Pass 2 marked `flagged` (its source turn or its speaker is flagged: possible minor, individual case) must not
-- be served (#3076, AGENTS.md privacy). Any row returned is a flagged side that reached meeting_reading_side.

select s.video_id, s.proposition_slug, s.turn_id, s.speaker_label
from {{ ref('meeting_reading_side') }} as s
join {{ ref('stg_meeting_pass2') }} as l on l.video_id = s.video_id and l.prompt_version = s.prompt_version
cross join lateral jsonb_array_elements(l.sides_kept) as k(value)
where l.is_latest_passed
  and k.value ? 'flagged'
  and k.value ->> 'proposition_slug' = s.proposition_slug
  and k.value ->> 'turn_id' = s.turn_id
  and k.value ->> 'speaker_label' = s.speaker_label
