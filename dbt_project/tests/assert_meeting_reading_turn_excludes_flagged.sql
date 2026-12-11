{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- No served turn is one Pass 2 flagged (possible minor, student, individual case), sits in the same speaker's unbroken
-- run as a flagged turn, belongs to a flagged speaker who is not official or staff, or belongs to a speaker Pass 2 gave
-- the student role on any turn (#3090, AGENTS.md privacy). Any row returned is a turn that should have been left out.

with latest as (
    select video_id, transcript_id, flags from {{ ref('stg_meeting_pass2') }} where is_latest_passed
),

t as (
    select
        s.video_id, s.turn_id, s.turn_no, lower(trim(coalesce(s.role, ''))) as role,
        coalesce(nullif(trim(s.speaker_label), ''), '?') as speaker_label,
        s.turn_no - row_number() over (
            partition by s.video_id, coalesce(nullif(trim(s.speaker_label), ''), '?') order by s.turn_no
        ) as run_no
    from {{ ref('stg_meeting_pass2_turn') }} as s
    join latest as l on l.video_id = s.video_id and l.transcript_id = s.transcript_id
),

flagged as (
    select t.*
    from latest as l
    cross join lateral jsonb_array_elements(l.flags) as f(value)
    join t on t.video_id = l.video_id and t.turn_id = f.value ->> 'turn_id'
)

select m.video_id, m.turn_id, 'flagged turn or run' as why
from {{ ref('meeting_reading_turn') }} as m
join t on t.video_id = m.video_id and t.turn_id = m.turn_id
join flagged as f on f.video_id = t.video_id and f.speaker_label = t.speaker_label and f.run_no = t.run_no

union all

select m.video_id, m.turn_id, 'flagged private speaker'
from {{ ref('meeting_reading_turn') }} as m
join flagged as f on f.video_id = m.video_id and f.speaker_label = m.speaker_label
where f.role not in ('official', 'staff')

union all

select m.video_id, m.turn_id, 'student speaker'
from {{ ref('meeting_reading_turn') }} as m
join t on t.video_id = m.video_id and t.speaker_label = m.speaker_label
where t.role = 'student'
