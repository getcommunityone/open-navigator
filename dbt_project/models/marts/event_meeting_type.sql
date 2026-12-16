{{
    config(
        materialized='table',
        indexes=[
            {'columns': ['event_meeting_id'], 'unique': True},
            {'columns': ['video_id'], 'type': 'btree'},
            {'columns': ['state_code'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        contract={'enforced': true},
        tags=['marts', 'event-extraction', 'serving']
    )
}}

/*
    public.event_meeting_type (#841): narrow serving projection of meeting_type for
    analysed meetings so public-schema APIs (/api/decisions, /api/decisions/{id},
    /api/meetings/{id}) can show the meeting type label without publishing the full
    event_youtube_with_jurisdiction catalog to Neon.

    Grain: one row per analysed meeting (event_meeting_id) whose video_id has a
    non-blank meeting_type in event_youtube_with_jurisdiction.
    PK: event_meeting_id (FK -> event_meeting.event_meeting_id).
*/

with yt_type as (
    select distinct on (y.video_id)
        y.video_id::text            as video_id,
        btrim(y.meeting_type)::text as meeting_type
    from {{ ref('event_youtube_with_jurisdiction') }} y
    where y.video_id is not null
      and y.meeting_type is not null
      and btrim(y.meeting_type) <> ''
    order by y.video_id, btrim(y.meeting_type)
)

select
    em.event_meeting_id::integer    as event_meeting_id,
    em.video_id::text               as video_id,
    em.state_code::text             as state_code,
    y.meeting_type::text            as meeting_type
from {{ ref('event_meeting') }} em
join yt_type y
  on y.video_id = em.video_id
where em.video_id is not null
