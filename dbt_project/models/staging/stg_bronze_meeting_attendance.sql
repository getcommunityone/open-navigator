{{ config(materialized='view', tags=['staging', 'meetings', 'officials']) }}

/*
    Who was present at a meeting (#2482), typed and trimmed from bronze.bronze_meeting_attendance (written by
    `python -m ingestion.meetings.attendance`). One row per (meeting_id, member_name_key). Only titled members
    reach bronze; residents and self-introduced speakers never do.
    Design: web_docs/docs/development/officials-seen-in-meetings.md
*/

select
    btrim(a.meeting_id)::text           as meeting_id,
    btrim(a.member_name_key)::text      as member_name_key,
    btrim(a.member_name)::text          as member_name,
    btrim(a.title)::text                as title,
    a.source::text                      as source,
    a.matched_text::text                as matched_text,
    a.char_offset::integer              as char_offset,
    a.extractor_version::text           as extractor_version,
    a.source_url::text                  as source_url,
    a.fetched_at                        as fetched_at
from {{ source('bronze', 'bronze_meeting_attendance') }} as a
where nullif(btrim(a.meeting_id), '') is not null
  and nullif(btrim(a.member_name_key), '') is not null
