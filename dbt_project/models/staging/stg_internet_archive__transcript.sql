{{ config(materialized='view', tags=['staging', 'internet_archive']) }}

/*
    Staging: the words of an archive.org recording, from its own caption file (#5700). GRAIN: one row per identifier. PK identifier.

    Only files that gave text (status 'ok'). segments is the same text with its times, [{text, start, duration}] in seconds,
    the shape event_documents carries. No speaker is named in a caption file.
*/

select
    btrim(identifier)::text         as identifier,
    transcript_text::text           as transcript_text,
    segments::jsonb                 as segments,
    coalesce(language, 'en')::text  as language,
    fetched_at::timestamptz         as fetched_at
from {{ source('bronze', 'bronze_internet_archive_transcript') }}
where status = 'ok'
  and nullif(btrim(transcript_text), '') is not null
