{{ config(materialized='view') }}

/*
    Staging (#3076): the transcript turns Pass 2 read, typed. One row per (video_id, transcript_id, turn_id). turn_id is
    the T1, T2 ... number Pass 2 gave each turn in time order, so a side's or a flag's turn_id joins straight to it.
    Heard names are whole here; the marts apply the privacy rules.
*/

select
    t.video_id::text         as video_id,
    t.transcript_id::text    as transcript_id,
    t.turn_id::text          as turn_id,
    t.turn_no::integer       as turn_no,
    t.speaker_label::text    as speaker_label,
    t.role::text             as role,
    t.speaker_name::text     as speaker_name,
    t.start_seconds::integer as start_seconds,
    t.turn_text::text        as turn_text,
    t.loaded_at              as loaded_at
from {{ source('bronze', 'bronze_meeting_pass2_turn') }} as t
