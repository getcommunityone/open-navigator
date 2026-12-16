{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- #3357: place, park and business names the meeting's mentions found (by rule or gazetteer) are served, not "[name]".
-- The owner's test meeting is Northport town hall mLiEsTJmmFQ (2026-04-23). A row is a served turn whose bronze text
-- names one of its places but whose served text lost it. Zero rows when that meeting isn't in the warehouse.

with checks(term) as (
    values ('River Run Park'), ('Northport Shore'), ('River Run Retreat')
),

bronze_turn as (
    select t.video_id, t.transcript_id, t.turn_id, t.turn_text
    from {{ ref('stg_meeting_pass2_turn') }} as t
    where t.video_id = 'mLiEsTJmmFQ'
)

select s.video_id, s.turn_id, c.term, s.text
from {{ ref('meeting_reading_turn') }} as s
join bronze_turn as b on b.video_id = s.video_id and b.transcript_id = s.transcript_id and b.turn_id = s.turn_id
join checks as c on position(c.term in b.turn_text) > 0
where s.text is not null
  and position(c.term in s.text) = 0
