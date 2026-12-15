{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'transcripts', 'timeline'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['state_code', 'meeting_year']},
            {'columns': ['jurisdiction_name']}
        ]
    )
}}

/*
    Recorded meetings per government per year (#1140): the denominator for a topic's share of the record.

    GRAIN: one row per (state_code, jurisdiction_id, jurisdiction_name, meeting_year).
    A "recorded meeting" is a distinct meeting with a usable transcript, counted from the SAME catalog the numerator
    (topic_meeting_year) reads, so meetings / recorded_meetings is a real share (#2596):
      - every dated transcript in event_documents with a search vector (localview, openpublica, YouTube captions, ...),
        placed by event_documents' state_code and jurisdiction_name, as int_transcript_keyword_topic places it; and
      - every meeting video in event_youtube_with_jurisdiction (junk channels gated out) with a transcript in
        stg_bronze_event_youtube_transcript, placed by that catalog, as data_center_meeting_mention places it.
    A meeting in both is counted once, placed by event_documents. Before #2596 only the second set was counted, so
    OpenPublica transcripts raised topic counts but not this one, and shares ran far too high (Texas, jobs and
    workforce, 2026: "85.9%").

    One meeting, one count (#3218): every copy carries meeting_source_map's meeting_key, and one row is kept per key (the
    main copy, the YouTube or platform one, when it is in this catalog), dated by meeting_source_map.meeting_date (the
    YouTube or government date, never Open Publica's when a copy matched). An Open Publica copy of a YouTube meeting no
    longer counts a second time.

    Student-event videos are left out, as in topic_meeting_year (#2030). Meetings with no date, or a date in the future
    (a wrong source date, #472), are left out: they can't be placed on a year. meeting_year is an integer (CLAUDE.md,
    calendar years); the API serializes it as a string. No LLM, rebuilt on every dbt run; a table because it is slow live.
*/

with keyed as (
    -- The catalog itself (event_documents transcripts plus the YouTube catalog's transcribed videos, placed, dated,
    -- student events dropped, jurisdiction_id kept only when jurisdictions knows it) is int_recorded_meeting (#2848).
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
      -- #2030, every copy of a student event included (#3218).
      and not exists (
          select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m0.video_id
      )
      -- #3697: a second plain NOT EXISTS, not IN (a, b), so the planner can hash both.
      and not exists (
          select 1 from {{ ref('student_event_video') }} as sv
          where sv.video_id = coalesce(k.meeting_key, m0.video_id)
      )
),

-- #3218: one row per meeting, the main copy first.
one_per_meeting as (
    select distinct on (meeting_key) *
    from keyed
    order by meeting_key, (video_id = meeting_key) desc, video_id
)

select
    md5(
        coalesce(state_code, '') || '|' || coalesce(jurisdiction_id, '') || '|'
        || coalesce(jurisdiction_name, '') || '|' || extract(year from meeting_date)::int::text
    )::text                                         as recorded_meeting_year_id,
    state_code::text                                as state_code,
    max(state)::text                                as state,
    jurisdiction_id::text                           as jurisdiction_id,
    jurisdiction_name::text                         as jurisdiction_name,
    extract(year from meeting_date)::integer        as meeting_year,
    count(*)::integer                               as recorded_meetings
from one_per_meeting as m
where meeting_date <= current_date
group by state_code, jurisdiction_id, jurisdiction_name, extract(year from meeting_date)
