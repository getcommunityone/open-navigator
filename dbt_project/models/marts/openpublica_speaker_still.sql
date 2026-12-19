{{ config(materialized='table', tags=['marts', 'openpublica']) }}

/*
    gold.openpublica_speaker_still (#4241): one archive.org still per (meeting_id, speaker_number)
    for verified official/staff turns in Open Publica meetings.

    GRAIN: one row per (meeting_id, speaker_number).
    PK   : (meeting_id, speaker_number)
    FK   : meeting_id -> meeting_openpublica

    Privacy & safety:
      * Upstream fetcher (ingestion.openpublica.fetch_archive_stills) emits officials and staff only;
        residents wait for the owner's decision, and minors are excluded across the whole meeting.
      * School board meetings are excluded here too (NOT EXISTS against int_school_board_recording).
      * Only https://archive.org/ URLs with still_seconds within [turn_start_seconds, turn_end_seconds].
      * Not tagged 'serving' — stays local until the 30-card eye check on #4241 is complete.
*/

select
    s.meeting_id::text             as meeting_id,
    s.speaker_number::integer      as speaker_number,
    s.still_url::text              as still_url,
    s.still_seconds::integer       as still_seconds,
    s.turn_start_seconds::integer  as turn_start_seconds,
    s.turn_end_seconds::integer    as turn_end_seconds
from {{ source('bronze', 'bronze_openpublica_speaker_still') }} as s
inner join {{ ref('meeting_openpublica') }} as mo
    on mo.meeting_id = s.meeting_id
where s.still_url like 'https://archive.org/%'
  and s.still_seconds between s.turn_start_seconds and s.turn_end_seconds
  and not exists (
      select 1
      from {{ ref('int_school_board_recording') }} as sb
      where sb.video_id = 'openpublica:' || s.meeting_id
         or (mo.video_id is not null and sb.video_id = mo.video_id)
  )
