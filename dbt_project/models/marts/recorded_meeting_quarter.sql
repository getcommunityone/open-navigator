{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'transcripts', 'timeline'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['state_code', 'meeting_quarter']},
            {'columns': ['jurisdiction_name']}
        ]
    )
}}

/*
    Recorded meetings per government per calendar quarter (#1262): the quarterly denominator for
    GET /api/data-centers/comment-metrics (mentions_per_meeting_by_quarter.recorded_meetings and share).

    GRAIN: one row per (state_code, jurisdiction_id, jurisdiction_name, meeting_quarter).
    Uses the exact same deduplicated catalog as recorded_meeting_year (#1140, #2596, #3218):
    int_recorded_meeting keyed by meeting_source_map.meeting_key, student_event_video excluded,
    undated and future-dated meetings excluded.
*/

with keyed as (
    select
        m0.video_id,
        coalesce(k.meeting_date, m0.meeting_date)       as meeting_date,
        m0.state_code,
        m0.state,
        m0.jurisdiction_id,
        m0.jurisdiction_name,
        coalesce(k.meeting_key, m0.video_id)            as meeting_key
    from {{ ref('int_recorded_meeting') }} as m0
    left join {{ ref('meeting_source_map') }} as k on k.source_id = m0.video_id
    where m0.meeting_date is not null
      and not exists (
          select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m0.video_id
      )
      and not exists (
          select 1 from {{ ref('student_event_video') }} as sv
          where sv.video_id = coalesce(k.meeting_key, m0.video_id)
      )
),

one_per_meeting as (
    select distinct on (meeting_key) *
    from keyed
    order by meeting_key, (video_id = meeting_key) desc, video_id
),

quartered as (
    select
        state_code,
        state,
        jurisdiction_id,
        jurisdiction_name,
        to_char(meeting_date, 'YYYY') || '-Q' || extract(quarter from meeting_date)::int as meeting_quarter
    from one_per_meeting
    where meeting_date <= current_date
)

select
    md5(
        coalesce(state_code, '') || '|' || coalesce(jurisdiction_id, '') || '|'
        || coalesce(jurisdiction_name, '') || '|' || meeting_quarter
    )::text                                         as recorded_meeting_quarter_id,
    state_code::text                                as state_code,
    max(state)::text                                as state,
    jurisdiction_id::text                           as jurisdiction_id,
    jurisdiction_name::text                         as jurisdiction_name,
    meeting_quarter::text                           as meeting_quarter,
    count(*)::integer                               as recorded_meetings
from quartered
group by state_code, jurisdiction_id, jurisdiction_name, meeting_quarter
