{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_key', 'data_centers'],
        indexes=[{'columns': ['duplicate_video_id'], 'unique': True}, {'columns': ['kept_video_id']}]
    )
}}

{%- set same_day_score = 0.40 -%}
{%- set any_day_score = 0.70 -%}

/*
    The second upload of a meeting (#3010): ONE place that says which YouTube recordings are a second copy of a meeting
    we already count from another recording, so the meeting, comment and topic marts count it once.

    GRAIN: one row per duplicate_video_id (the recording held out); PK duplicate_video_id.
    FK   : kept_video_id and duplicate_video_id are YouTube video ids (the duplicate is linked to its kept
           recording here, never deleted: every source table still holds it).
    RULE : a pair in int_meeting_copy__youtube_pair (same government, dates within 3 days, both captions) is a copy
           when its score is at least {{ same_day_score }} on the same meeting date, or at least {{ any_day_score }} on dates up to 3 days
           apart. Chosen from the Alabama measurement (#3010): the score is the head/tail sample, not the whole
           caption, so a full copy scores about 0.7 to 1.0 and a copy whose other end is longer (a combined
           "Committee Meetings" video against one committee's video) scores 0.4 to 0.6. Same-date pairs below 0.40
           are different videos of one government's day (a committee against the combined recording at 0.26).
    KEPT : the pair's kept recording is the one with the longer transcript, then the smaller video id. When the kept
           recording is itself the duplicate of a third, the duplicate follows the chain to the end (a total order,
           so no cycle), so kept_video_id is never itself a duplicate_video_id. A duplicate with several kept
           candidates takes the best-scoring one.
*/


with pair as (
    select * from {{ ref('int_meeting_copy__youtube_pair') }}
),

qualifying as (
    select * from pair
    where (same_date and score >= {{ same_day_score }}) or score >= {{ any_day_score }}
),

best as (
    select distinct on (duplicate_video_id)
        duplicate_video_id, kept_video_id, jurisdiction_id, state_code, shared_runs, score
    from qualifying
    order by duplicate_video_id, score desc, kept_video_id
),

-- Follow kept -> its own kept, up to three hops (a longer chain does not occur; the unique test below would show it).
hop1 as (
    select b.duplicate_video_id, coalesce(b2.kept_video_id, b.kept_video_id) as kept_video_id,
           b.jurisdiction_id, b.state_code, b.shared_runs, b.score
    from best as b
    left join best as b2 on b2.duplicate_video_id = b.kept_video_id
),

hop2 as (
    select h.duplicate_video_id, coalesce(b2.kept_video_id, h.kept_video_id) as kept_video_id,
           h.jurisdiction_id, h.state_code, h.shared_runs, h.score
    from hop1 as h
    left join best as b2 on b2.duplicate_video_id = h.kept_video_id
),

hop3 as (
    select h.duplicate_video_id, coalesce(b2.kept_video_id, h.kept_video_id) as kept_video_id,
           h.jurisdiction_id, h.state_code, h.shared_runs, h.score
    from hop2 as h
    left join best as b2 on b2.duplicate_video_id = h.kept_video_id
)

select
    duplicate_video_id::text   as duplicate_video_id,
    kept_video_id::text        as kept_video_id,
    jurisdiction_id::text      as jurisdiction_id,
    state_code::text           as state_code,
    shared_runs::integer       as shared_runs,
    score::numeric             as score
from hop3
