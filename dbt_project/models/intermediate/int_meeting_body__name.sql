{{
    config(
        materialized='view',
        tags=['intermediate', 'meeting_body']
    )
}}

/*
    Every name a source gives for the body that held a meeting (#2821), before it is mapped to a body type.

    GRAIN: one row per video_id per source name (a meeting can have several). source_rank orders the sources, best
    first; the meeting title (rank 4) is added in meeting_body_type, which reads int_recorded_meeting.
      1 localview     LocalView's own meeting_type, a fixed list (UNKNOWN left out)
      2 event_meeting the analysed meeting's body_name
      3 openpublica   Open Publica's portal section; keyed 'openpublica:<meeting_id>', as event_documents keys its
                      transcripts, and also by video_id when the meeting has a video
      5 catalog       the YouTube catalog's rough meeting_type ("City Council", "Board"), for non-LocalView videos
*/

select datasource_id::text as video_id, 'localview'::text as body_source, 1 as source_rank, trim(meeting_type)::text as body_name
from {{ source('bronze', 'bronze_events_localview') }}
where nullif(trim(datasource_id), '') is not null
  and nullif(trim(meeting_type), '') is not null
  and upper(trim(meeting_type)) <> 'UNKNOWN'

union all

select video_id::text, 'event_meeting', 2, trim(body_name)::text
from {{ ref('event_meeting') }}
where nullif(trim(video_id), '') is not null
  and nullif(trim(body_name), '') is not null

union all

select ('openpublica:' || meeting_id)::text, 'openpublica', 3, trim(body_name)::text
from {{ ref('meeting_openpublica') }}
where nullif(trim(body_name), '') is not null

union all

select video_id::text, 'openpublica', 3, trim(body_name)::text
from {{ ref('meeting_openpublica') }}
where nullif(trim(video_id), '') is not null
  and nullif(trim(body_name), '') is not null

union all

select video_id::text, 'catalog', 5, trim(meeting_type)::text
from {{ ref('event_youtube_with_jurisdiction') }}
where coalesce(datasource, '') <> 'localview'
  and nullif(trim(video_id), '') is not null
  and nullif(trim(meeting_type), '') is not null
