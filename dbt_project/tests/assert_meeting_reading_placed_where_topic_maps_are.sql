{{ config(tags=['data_quality', 'meeting_reading'], severity='warn') }}

-- #3229: a read meeting is placed where the topic maps place it. Any row returned is a problem:
--   * a meeting the topic maps count in one state (its topic_transcript_link rows) has no jurisdiction_id, or one in
--     another state;
--   * a meeting the county map places (topic_place_meeting: event_youtube_with_jurisdiction's government, in the link's
--     state) is on a different government in meeting_reading.
-- Warn, not error: a failure must not stop the turn transcript and the map tables from building.

with link as (
    select video_id, min(state_code) as state_code
    from {{ ref('topic_transcript_link') }}
    where state_code is not null
    group by video_id
    having count(distinct state_code) = 1
),

-- the government topic_place_meeting draws the video on (same rule: one per video, in jurisdictions, in the link's state)
video as (
    select distinct on (video_id) video_id, nullif(trim(jurisdiction_id), '') as jurisdiction_id
    from {{ ref('event_youtube_with_jurisdiction') }}
    order by video_id
),

map_place as (
    select v.video_id, j.jurisdiction_id
    from video as v
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
    join link as l on l.video_id = v.video_id and l.state_code = j.state_code
),

-- #4049: a video a hand-reviewed override deliberately leaves with no government (a federal body such as the TVA, a
-- citizen-media channel) is meant to have no jurisdiction_id, so it isn't a problem here.
unplaced_on_purpose as (
    select video_id
    from {{ ref('int_youtube__attribution_override') }}
    where jurisdiction_id is null
)

-- concat() and coalesce() so a row never has a null problem (#4049): with ||, a null state_code made the whole line null.
select concat(r.video_id, ' has a topic link but no jurisdiction_id') as problem
from {{ ref('meeting_reading') }} as r
join link as l on l.video_id = r.video_id
where r.jurisdiction_id is null
  and r.video_id not in (select video_id from unplaced_on_purpose where video_id is not null)

union all

select concat(r.video_id, ' is placed in ', coalesce(r.state_code, 'no state'), ' but the topic maps count it in ', l.state_code)
from {{ ref('meeting_reading') }} as r
join link as l on l.video_id = r.video_id
where r.jurisdiction_id is not null and r.state_code is distinct from l.state_code

union all

select concat(r.video_id, ' is on ', coalesce(r.jurisdiction_id, 'no place'), ' but the county map draws it on ', m.jurisdiction_id)
from {{ ref('meeting_reading') }} as r
join map_place as m on m.video_id = r.video_id
where r.jurisdiction_id is distinct from m.jurisdiction_id
