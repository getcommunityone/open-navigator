{{ config(materialized='table', tags=['marts', 'internet_archive']) }}

/*
    Mart: government meetings from archive.org's Community Media collection matched to a jurisdiction (#4889, #4740).

    Grain: one row per archive.org identifier (PK).
    Only matched government-body meetings (jurisdiction_id IS NOT NULL AND is_government_meeting) are served here.
    No summary or transcript is ever fabricated: has_transcript is false until real caption files (.srt/.vtt/asr)
    are downloaded and loaded, and summary_status is 'none'.
*/

with

src as (
    select * from {{ ref('int_internet_archive_meeting') }}
    where jurisdiction_id is not null
      and is_government_meeting
)

select
    s.identifier,
    s.jurisdiction_id,
    s.source_url,
    ('https://archive.org/embed/' || s.identifier)::text as embed_url,
    s.title,
    s.meeting_date,
    s.creator,
    s.youtube_video_id,
    case
        when s.youtube_video_id is not null
            then ('https://www.youtube.com/watch?v=' || s.youtube_video_id)::text
    end as youtube_url,
    s.match_method,
    s.in_meeting_video_jurisdiction,
    b.subjects,
    false::boolean as has_transcript,
    'none'::text as summary_status,
    s.fetched_at
from src as s
left join {{ ref('stg_bronze_internet_archive_item') }} as b using (identifier)
