{{ config(tags=['meeting_reading', 'privacy']) }}

-- #3459: a name taken from a speaker's own words ("my name is ...") is only ever given to a turn that is not an
-- official's or staff member's, and is always at least a first and last name. Any row returned is a problem.
select video_id, transcript_id, turn_id, role, speaker_name
from {{ ref('stg_meeting_pass2_turn') }}
where speaker_name_source = 'own_words'
  and (coalesce(lower(role), '') in ('official', 'staff') or speaker_name !~ '^\S+\s+\S+')
