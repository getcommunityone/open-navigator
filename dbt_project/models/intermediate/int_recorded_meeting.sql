{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_body'],
        indexes=[
            {'columns': ['video_id'], 'unique': True},
            {'columns': ['jurisdiction_id'], 'type': 'btree'}
        ]
    )
}}

/*
    Recorded meetings (#2821): one row per distinct meeting with a usable transcript, the same catalog
    recorded_meeting_year counts (#1140, #2596), with its title and the government's type.

    GRAIN: one row per video_id.
      - every dated transcript in event_documents with a search vector (localview, openpublica, YouTube captions, ...),
        placed by event_documents; and
      - every meeting video in event_youtube_with_jurisdiction (junk channels gated out) with a transcript in
        stg_bronze_event_youtube_transcript, placed by that catalog.
    A meeting in both is one row, placed by event_documents. Student-event videos and meetings with no date, or a date
    in the future, are left out, as in recorded_meeting_year. jurisdiction_id is kept only when jurisdictions knows it.

    recorded_meeting_year aggregates this model (#2848), so the share denominator and this meeting list are one catalog.
*/

select m.*
from {{ ref('int_recorded_meeting__placed') }} as m
where not exists (
      select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m.video_id
  )
