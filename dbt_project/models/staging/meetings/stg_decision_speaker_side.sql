{{ config(materialized='view') }}

/*
    Who spoke for or against each agenda item of a meeting read in full, typed. One row per speaker and item; an item
    nobody spoke on has one row with speaker_no 0 and no speaker.
    PK : (video_id, item_number, speaker_no)

    quote_is_clear is false when the reader's note says the caption text is garbled, unverified or broken up. A note
    that only explains the reader's judgment of the side does not count against the quote.
*/

select
    s.video_id::text                as video_id,
    s.item_number::text             as item_number,
    s.speaker_no::integer           as speaker_no,
    s.item_title::text              as item_title,
    s.lead::boolean                 as is_lead,
    s.outcome::text                 as outcome,
    s.outcome !~* '^no (committee )?vote\y' as had_vote,
    s.ayes::integer                 as ayes,
    s.nays::integer                 as nays,
    s.speaker_display::text         as speaker_display,
    s.speaker_group::text           as speaker_group,
    s.side::text                    as side,
    s.quote::text                   as quote,
    floor(s.start_seconds)::integer as start_seconds,
    (
        s.quote is not null
        and coalesce(s.quote_note, '') !~* '(garbled|captured|captions|not verified|broken up)'
    )                               as quote_is_clear
from {{ source('bronze', 'bronze_decision_speaker_side') }} as s
