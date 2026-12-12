{{ config(tags=['data_quality', 'meeting_reading']) }}

-- #3260: a pass2-v2 sides re-read sits beside the pass2-v1 read of the same meeting. Exactly one passed report per
-- video_id may be latest, so each meeting is one row in meeting_reading and side ids never repeat.
-- Part 1 is a fixture (two prompt versions for one meeting, plus a failed newer v2 and a second meeting) run through
-- the same macro the staging model uses; part 2 checks the live marts. Any row returned is a failure.

with fixture as (
    select * from (values
        ('m1', 'pass2-v1', true,  timestamp '2026-12-01 10:00', timestamp '2026-12-01 10:05'),
        ('m1', 'pass2-v2', true,  timestamp '2026-12-05 10:00', timestamp '2026-12-05 10:05'),
        ('m1', 'pass2-v2', false, timestamp '2026-12-09 10:00', timestamp '2026-12-09 10:05'),
        ('m2', 'pass2-v1', true,  timestamp '2026-12-02 10:00', timestamp '2026-12-02 10:05')
    ) as t(video_id, prompt_version, passed, run_at, loaded_at)
),
flagged as (
    select f.*, {{ pass2_is_latest_passed('f') }} as is_latest_passed from fixture as f
),
fixture_failures as (
    select 'fixture: ' || video_id as failure
    from flagged
    where is_latest_passed
    group by video_id
    having count(*) <> 1
    union all
    select 'fixture: wrong winner ' || video_id || ' ' || prompt_version
    from flagged
    where is_latest_passed and not (
        (video_id = 'm1' and prompt_version = 'pass2-v2' and run_at = timestamp '2026-12-05 10:00')
        or (video_id = 'm2' and prompt_version = 'pass2-v1'))
),
live_failures as (
    select 'stg: two latest for ' || video_id as failure
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
    group by video_id
    having count(*) > 1
    union all
    select 'meeting_reading: repeated ' || video_id
    from {{ ref('meeting_reading') }}
    group by video_id
    having count(*) > 1
    union all
    select 'meeting_reading_side: repeated id ' || meeting_reading_side_id
    from {{ ref('meeting_reading_side') }}
    group by meeting_reading_side_id
    having count(*) > 1
)
select failure from fixture_failures
union all
select failure from live_failures
