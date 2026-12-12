{{ config(materialized='view') }}

/*
    Staging (#3264): the mentions code found in each transcript turn, typed. One row per
    (video_id, transcript_id, turn_id, mention_kind, mention_norm). Heard names are whole here; the
    meeting_reading_mention mart applies the privacy rules.
*/

select
    m.video_id::text         as video_id,
    m.transcript_id::text    as transcript_id,
    m.turn_id::text          as turn_id,
    m.start_seconds::integer as start_seconds,
    m.mention_kind::text     as mention_kind,
    m.mention_norm::text     as mention_norm,
    m.mention_text::text     as mention_text,
    m.matched_id::text       as matched_id,
    m.matched_text::text     as matched_text,
    m.match_method::text     as match_method,
    m.score::numeric         as score,
    m.loaded_at              as loaded_at
from {{ source('bronze', 'bronze_meeting_mention') }} as m
