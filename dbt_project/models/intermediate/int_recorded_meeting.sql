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

    recorded_meeting_year still carries its own copy of this logic; moving it onto this model is a follow-up.
*/

with transcripts as (
    select distinct video_id
    from {{ ref('stg_bronze_event_youtube_transcript') }}
),

youtube as (
    select distinct on (e.video_id)
        e.video_id,
        case when e.event_date > current_date then null else e.event_date end as meeting_date,
        nullif(trim(e.state_code), '')                                        as state_code,
        nullif(trim(e.state), '')                                             as state,
        nullif(trim(e.jurisdiction_id), '')                                   as jurisdiction_id,
        nullif(trim(e.jurisdiction_name), '')                                 as jurisdiction_name,
        nullif(trim(e.jurisdiction_type), '')                                 as jurisdiction_type,
        nullif(trim(e.title), '')                                             as title
    from {{ ref('event_youtube_with_jurisdiction') }} as e
    inner join transcripts as t on t.video_id = e.video_id
    where nullif(trim(e.video_id), '') is not null
    order by e.video_id, e.event_date desc nulls last
),

documents as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_date                          as meeting_date,
        nullif(trim(d.state_code), '')        as state_code,
        nullif(trim(d.state), '')             as state,
        nullif(trim(d.jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(d.jurisdiction_type), '') as jurisdiction_type,
        nullif(trim(d.event_title), '')       as title
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and nullif(trim(d.video_id), '') is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
      and nullif(trim(d.state_code), '') is not null
    order by d.video_id, d.content_length desc nulls last
),

meetings as (
    select
        d.video_id,
        d.meeting_date,
        d.state_code,
        coalesce(d.state, case when y.state_code = d.state_code then y.state end) as state,
        case when y.state_code = d.state_code and y.jurisdiction_name = d.jurisdiction_name
             then y.jurisdiction_id end                                         as jurisdiction_id,
        d.jurisdiction_name,
        coalesce(d.jurisdiction_type, y.jurisdiction_type)                      as jurisdiction_type,
        coalesce(d.title, y.title)                                              as title
    from documents as d
    left join youtube as y on y.video_id = d.video_id

    union all

    select y.video_id, y.meeting_date, y.state_code, y.state, y.jurisdiction_id, y.jurisdiction_name,
           y.jurisdiction_type, y.title
    from youtube as y
    where not exists (select 1 from documents as d where d.video_id = y.video_id)
)

select
    m.video_id::text                                            as video_id,
    m.meeting_date::date                                        as meeting_date,
    m.state_code::text                                          as state_code,
    m.state::text                                               as state,
    j.jurisdiction_id::text                                     as jurisdiction_id,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    coalesce(j.jurisdiction_type, m.jurisdiction_type)::text    as jurisdiction_type,
    m.title::text                                               as title
from meetings as m
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id::text = m.jurisdiction_id
where m.meeting_date is not null
  and not exists (
      select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m.video_id
  )
