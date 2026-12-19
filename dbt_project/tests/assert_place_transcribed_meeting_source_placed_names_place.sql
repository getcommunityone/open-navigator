-- #4658: a town's list never shows another place's meeting that only its transcript source placed there. A row that
-- the YouTube catalog doesn't place in the same government, and that isn't an Open Publica meeting (LocalView,
-- Granicus), must name its own place (3 letters or more) in its title, and must not be a known wrong-state placement (Hammond IL, #4669). Before #4658's gate, New Brunswick NJ
-- listed Linden, Edison and Middlesex College meetings. Rows returned = failures.
with listed as (
    select
        p.video_id,
        p.meeting_title,
        p.jurisdiction_id,
        lower(trim(regexp_replace(
            regexp_replace(j.name, '\s*\(.*\)$', ''),
            '\s+(city|town|village|borough|township|county|metropolitan government.*)$', '', 'i'
        ))) as short_name
    from {{ ref('place_transcribed_meeting') }} as p
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
    where p.video_id not like 'openpublica:%'
      and not exists (
          select 1 from {{ ref('event_youtube_with_jurisdiction') }} as y
          where y.video_id::text = p.video_id and nullif(trim(y.jurisdiction_id), '') = p.jurisdiction_id
      )
)

select video_id, meeting_title, jurisdiction_id
from listed
where length(short_name) < 3
   or position(short_name in lower(meeting_title)) = 0
   or jurisdiction_id = 'hammond_1732499'
