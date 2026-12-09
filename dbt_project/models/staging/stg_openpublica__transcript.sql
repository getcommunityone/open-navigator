{{ config(materialized='view') }}

/*
    Staging: Open Publica transcripts (#2190, #2284). One row per meeting_id whose transcript downloaded with text.

    The loader writes `transcript_text` (plain text). The timed segments are in `raw` -> 'segments' (the legacy
    `segments` column is empty); `segments` here is that array cut down to `[{start, text}]` in seconds (#2725),
    so a quote can start the recording where it is said. Speaker labels and names are never carried: speaker names are
    served as "First L." or not at all, and a start time needs neither. Rows with status 'empty' (Open Publica has no
    text) are left out. The legacy columns `text` and `metadata` are always empty and are not read.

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
        fetched_at::timestamptz             as fetched_at,
        case when jsonb_typeof(raw -> 'segments') = 'array' then (
            select jsonb_agg(
                       jsonb_build_object(
                           'start', round((e.value ->> 'start')::numeric, 2),
                           'text', e.value ->> 'text'
                       )
                       order by e.ordinality
                   )
            from jsonb_array_elements(raw -> 'segments') with ordinality as e(value, ordinality)
            where (e.value ->> 'start') ~ '^[0-9]+(\.[0-9]+)?$'
        ) end                               as segments
    from source
),

derived as (
    select *
    from renamed
    where status = 'ok'
      and nullif(btrim(transcript_text), '') is not null
),

final as (
    select meeting_id, transcript_text, char_count, segment_count, fetched_at, segments
    from derived
)

select * from final
