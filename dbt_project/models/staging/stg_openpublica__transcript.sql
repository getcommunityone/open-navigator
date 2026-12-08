{{ config(materialized='view') }}

/*
    Staging: Open Publica transcripts (#2190, #2284). One row per meeting_id whose transcript downloaded with text.

    The loader writes `transcript_text` (plain text; timed segments stay in the gzipped cache under
    data/cache/openpublica/transcripts/). Rows with status 'empty' (Open Publica has no text) are left out. The legacy
    columns `text`, `segments` and `metadata` are always empty and are not read.

    Four-CTE template: source -> renamed -> derived -> final.
*/

with

source as (
    select * from {{ source('bronze', 'bronze_openpublica_transcript') }}
),

renamed as (
    select
        meeting_id::text                    as meeting_id,
        transcript_text::text               as transcript_text,
        char_count::integer                 as char_count,
        segment_count::integer              as segment_count,
        status::text                        as status,
        fetched_at::timestamptz             as fetched_at
    from source
),

derived as (
    select *
    from renamed
    where status = 'ok'
      and nullif(btrim(transcript_text), '') is not null
),

final as (
    select meeting_id, transcript_text, char_count, segment_count, fetched_at
    from derived
)

select * from final
