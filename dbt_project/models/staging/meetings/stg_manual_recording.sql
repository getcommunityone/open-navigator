{{ config(materialized='view') }}

/*
    One row per public meeting recording a person saved by hand (#3465), typed. The reading of one has
    video_id = recording_id ('facebook:<video id>'); meeting_reading places it at this jurisdiction.
    PK : recording_id
    FK : jurisdiction_id -> jurisdictions
*/

select
    r.recording_id::text          as recording_id,
    r.platform::text              as platform,
    r.source_url::text            as source_url,
    r.meeting_lookup_id::bigint   as meeting_lookup_id,
    r.jurisdiction_id::text       as jurisdiction_id,
    r.meeting_date::date          as meeting_date,
    r.title::text                 as title,
    r.duration_seconds::integer   as duration_seconds,
    r.fetched_at::timestamptz     as fetched_at
from {{ source('bronze', 'bronze_manual_recording') }} as r
