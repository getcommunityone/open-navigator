{{ config(tags=['data_quality', 'meeting_reading'], severity='warn') }}

-- #3229: a read meeting the topic maps count (it has a topic_transcript_link row) has a government in meeting_reading,
-- and in the same state the topic maps count it under. Warn, not error: a failure must not stop the turn transcript and
-- the map tables from building. Any row returned is a problem.

with link as (
    select video_id, min(state_code) as state_code
    from {{ ref('topic_transcript_link') }}
    where state_code is not null
    group by video_id
)

select r.video_id || ' has a topic link but no jurisdiction_id' as problem
from {{ ref('meeting_reading') }} as r
join link as l on l.video_id = r.video_id
where r.jurisdiction_id is null

union all

select r.video_id || ' is placed in ' || r.state_code || ' but the topic maps count it in ' || l.state_code
from {{ ref('meeting_reading') }} as r
join link as l on l.video_id = r.video_id
where r.state_code is distinct from l.state_code and r.jurisdiction_id is not null
