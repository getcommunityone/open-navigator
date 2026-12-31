-- #5903: only someone on that meeting's own agenda is served by full name. Everyone else must read "First L.".
select platform_meeting_speaker_id
from {{ ref('platform_meeting_speaker') }}
where speaker_title is null
  and speaker_display_name !~ '^\S+ \S\.$'
