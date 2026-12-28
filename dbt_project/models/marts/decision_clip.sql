{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'decisions', 'clips'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['event_meeting_id']},
            {'columns': ['video_id']}
        ],
        post_hook=[
            "create index on {{ this }} (meeting_date desc nulls last, event_decision_id)"
        ]
    )
}}

/*
    A playable clip per decision, for GET /api/reels (#5432).

    GRAIN: one row per event_decision_id that has a discussion window of at least 15 seconds
    (stg_decision_media_anchor, #559) in a YouTube recording.
    PK   : event_decision_id. FKs: event_meeting_id -> event_meeting, jurisdiction_id -> jurisdictions.
    The key into event_decision is a relationships test: that table is partitioned, with a composite primary key.

    Held out (AGENTS.md, "Minors and students" and "Content safety"):
      - school meetings: a school word in the government's or body's name (the Reels page's rule), a school board
        recording (int_school_board_recording), body type school_board, meeting type School Board, a school district;
      - recordings that show students at an event (student_event_video);
      - recordings that are not a meeting of a public body (int_not_a_meeting_recording).

    Jurisdiction and state come from the exact meeting-to-jurisdiction link (event_meeting_jurisdiction), which fills
    most meetings whose event_meeting row names no government; event_meeting is the fallback.
*/

with anchor as (
    select analysis_id, decision_id, window_start_seconds, window_end_seconds
    from {{ ref('stg_decision_media_anchor') }}
    where window_end_seconds - window_start_seconds >= 15
),

clip as (
    select
        d.event_decision_id::text                                        as event_decision_id,
        m.event_meeting_id,
        j.jurisdiction_id::text                                          as jurisdiction_id,
        m.video_id::text                                                 as video_id,
        a.window_start_seconds,
        a.window_end_seconds,
        btrim(d.headline)                                                as headline,
        coalesce(nullif(btrim(j.name), ''), nullif(btrim(m.jurisdiction_name), ''))::text as jurisdiction_name,
        coalesce(j.state_code, m.state_code)::text                       as state_code,
        coalesce(j.state_name, m.state)::text                            as state,
        nullif(btrim(m.body_name), '')                                   as body_name,
        {{ safe_iso_date('m.meeting_date') }}                            as meeting_date,
        m.jurisdiction_name                                              as meeting_jurisdiction_name,
        m.jurisdiction_type                                              as meeting_jurisdiction_type,
        j.jurisdiction_type                                              as linked_jurisdiction_type
    from anchor as a
    inner join {{ ref('event_decision') }} as d
        on d.analysis_id = a.analysis_id and d.decision_id = a.decision_id
    inner join {{ ref('event_meeting') }} as m
        on m.event_meeting_id = a.analysis_id
    left join {{ ref('event_meeting_jurisdiction') }} as mj
        on mj.event_meeting_id = m.event_meeting_id
    left join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = mj.jurisdiction_id
    where m.video_id ~ '^[A-Za-z0-9_-]{11}$'
      and nullif(btrim(d.headline), '') is not null
),

held_video as (
    select video_id from {{ ref('int_school_board_recording') }}
    union
    select video_id from {{ ref('meeting_body_type') }} where body_type = 'school_board'
    union
    select video_id from {{ ref('student_event_video') }}
    union
    select video_id from {{ ref('int_not_a_meeting_recording') }}
),

held_meeting as (
    select event_meeting_id from {{ ref('event_meeting_type') }} where meeting_type ilike '%school%'
)

select
    c.event_decision_id,
    c.event_meeting_id,
    c.jurisdiction_id,
    c.video_id,
    c.window_start_seconds,
    c.window_end_seconds,
    c.headline,
    c.jurisdiction_name,
    c.state_code,
    c.state,
    c.body_name,
    c.meeting_date
from clip as c
where concat_ws(' ', c.jurisdiction_name, c.meeting_jurisdiction_name, c.body_name)
        !~* 'school|board of education|\misd\M|unified|academy|student'
  and concat_ws(' ', c.meeting_jurisdiction_type, c.linked_jurisdiction_type) !~* 'school'
  and not exists (select 1 from held_video as v where v.video_id = c.video_id)
  and not exists (select 1 from held_meeting as h where h.event_meeting_id = c.event_meeting_id)
