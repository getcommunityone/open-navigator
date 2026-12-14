/*
    public.meeting_video_jurisdiction — the government each recorded meeting video is attached to (#1925).

    GRAIN: one row per video_id. Built from event_youtube_with_jurisdiction (one government per video, the same
    attribution topic_place_meeting uses), keeping only videos whose government exists in jurisdictions so the foreign
    key holds. The per-place meetings list (/api/topics/{id}/meetings-by-place) joins topic_transcript_link.video_id to
    it, so a place's meeting total equals the map's.

    A small projection: safe to rebuild (no bronze input is replaced). Since #3472 int_civic__decision_place reads it:
    a decision takes its government from its meeting's video first, so rebuild item_interestingness after it.

    PK : video_id
    FK : jurisdiction_id -> jurisdictions
*/

with video as (
    select distinct on (video_id) video_id, nullif(trim(jurisdiction_id), '') as jurisdiction_id
    from {{ ref('event_youtube_with_jurisdiction') }}
    where video_id is not null
    order by video_id
)

select
    v.video_id::text        as video_id,
    v.jurisdiction_id::text as jurisdiction_id,
    j.state_code::text      as state_code
from video as v
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
where v.jurisdiction_id is not null
