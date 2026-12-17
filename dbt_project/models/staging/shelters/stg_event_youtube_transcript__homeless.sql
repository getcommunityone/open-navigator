{{ config(materialized='view', tags=['staging', 'shelters', 'transcripts']) }}

/*
    Transcripts that talk about homelessness (#2317). Grain: one row per video_id.
    The source for linking meetings to shelters, food pantries and health centers
    (place_meeting_mention).

    Like stg_event_youtube_transcript__data_center, this reads bronze directly so the prefilter
    uses the exact expression of the table's GIN index, to_tsvector('english', coalesce(raw_text, '')).
    The prefilter uses single words only ('homeless', 'unhoused', 'unsheltered', 'encampment').
    Phrase queries ("food pantry") force a recheck of every candidate's full text and take
    minutes, where single words take seconds.
    Quality filters are the same as the data center model.
*/

select
    trim(t.video_id)::text                              as video_id,
    {{ strip_inline_timestamps('t.raw_text') }}::text   as raw_text,  -- no "[0:04:18]" caption stamps (#4305)
    case
        when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
            then t.segments
    end                                                 as segments,
    nullif(trim(t.caption_text_timed), '')::text        as caption_text_timed
from {{ source('bronze', 'bronze_event_youtube_transcript') }} as t
where to_tsvector('english', coalesce(t.raw_text, '')) @@ to_tsquery('english', 'homeless | unhoused | unsheltered | encampment')
  and lower(coalesce(trim(t.transcript_source), '')) not like 'excluded:%'
  and lower(coalesce(trim(t.transcript_source), '')) not like 'tombstone:%'
  and nullif(trim(t.video_id), '') is not null
