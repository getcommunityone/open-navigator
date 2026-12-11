{{ config(materialized='view') }}

/*
    Staging: Open Publica meetings (#2190). One row per meeting_id.

    summary is Open Publica's AI-written markdown ("may contain errors; the official record is authoritative").
    video_id is the YouTube id parsed from source_url by the loader (null for Granicus / CivicClerk / Swagit
    recordings). openpublica_url is the meeting page their citation rule asks us to link.

    Four-CTE template: source -> renamed -> derived -> final.
*/

with

source as (
    select * from {{ source('bronze', 'bronze_openpublica_meeting') }}
),

renamed as (
    select
        meeting_id::text                            as meeting_id,
        government_id::text                         as government_id,
        nullif(trim(title), '')::text               as title,
        meeting_date::date                          as meeting_date,
        epoch_timestamp::bigint                     as epoch_timestamp,
        duration_seconds::double precision          as duration_seconds,
        nullif(trim(category_name), '')::text       as body_name,
        nullif(trim(category_tag), '')::text        as body_tag,
        nullif(trim(summary), '')::text             as summary,
        coalesce(topics, '[]'::jsonb)               as topics,
        nullif(trim(source_url), '')::text          as source_url,
        nullif(trim(video_id), '')::text            as video_id,
        nullif(trim(video_url), '')::text           as video_url,
        nullif(trim(thumbnail_url), '')::text       as thumbnail_url,
        nullif(trim(transcript_url), '')::text      as transcript_url,
        ingestion_date::timestamptz                 as ingested_at
    from source
),

derived as (
    select
        *,
        ('https://www.openpublica.com/meetings/' || meeting_id)::text as openpublica_url,
        {{ date_in_title('title') }}::date                             as title_meeting_date
    from renamed
),

final as (
    select * from derived
)

select * from final
