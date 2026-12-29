{{ config(materialized='table') }}

/*
    gold.decision_speaker_side / public.decision_speaker_side: who spoke for or against each item of a meeting read in
    full. The meetings list reads the lead item (is_lead): what people argued about most, voted on or not.

    Grain: one row per (video_id, item_number, speaker_no). speaker_no 0 = nobody spoke for or against the item.
    PK: decision_speaker_side_id = md5(video_id | item_number | speaker_no)
    FK: video_id -> meeting_video_jurisdiction; jurisdiction_id -> jurisdictions

    A garbled quote is never served: quote is null and quote_rank is null; bronze keeps the words. quote_rank picks the
    quote to show for a side by one rule for both sides: a quote of one sentence first (captions often break a longer
    one), then the order people spoke in.
    School-board recordings are left out: a speaker there may be a student.
*/

select
    md5(s.video_id || '|' || s.item_number || '|' || s.speaker_no)::text as decision_speaker_side_id,
    s.video_id,
    s.item_number,
    s.speaker_no,
    s.item_title,
    s.is_lead,
    s.outcome,
    s.had_vote,
    s.ayes,
    s.nays,
    s.speaker_display,
    s.speaker_group,
    s.side,
    case when s.quote_is_clear then s.quote end::text as quote,
    s.start_seconds,
    case when s.quote_is_clear then
        row_number() over (
            partition by s.video_id, s.item_number, s.side, s.quote_is_clear
            order by (s.quote ~ '[.?!]\s+\S'), s.speaker_no
        )
    end::integer as quote_rank,
    v.jurisdiction_id::text as jurisdiction_id,
    v.state_code::text as state_code
from {{ ref('stg_decision_speaker_side') }} as s
join {{ ref('meeting_video_jurisdiction') }} as v on v.video_id = s.video_id
where not exists (
    select 1 from {{ ref('int_school_board_recording') }} as sb where sb.video_id = s.video_id
)
