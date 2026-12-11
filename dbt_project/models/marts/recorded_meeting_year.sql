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
        nullif(trim(e.jurisdiction_name), '')                                 as jurisdiction_name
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
        nullif(trim(d.jurisdiction_type), '') as jurisdiction_type
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and nullif(trim(d.video_id), '') is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
      and nullif(trim(d.state_code), '') is not null
    order by d.video_id, d.content_length desc nulls last
),

known_jurisdiction as (
    select jurisdiction_id::text as jurisdiction_id from {{ ref('jurisdictions') }}
),

-- #2918: a transcript not in the YouTube catalog still gets its place: Open Publica's own match, then the jurisdiction
-- with the same state, name and type, then the only jurisdiction with that state and name. In 41,766 Open Publica
-- meetings where the crosswalk and the unique-name match both resolve, they agree in all of them.
openpublica_place as (
    select 'openpublica:' || o.meeting_id::text as video_id, max(o.jurisdiction_id::text) as jurisdiction_id
    from {{ ref('meeting_openpublica') }} as o
    where o.jurisdiction_id is not null
    group by 1
),

-- A YouTube catalog id counts only when jurisdictions knows it (old ids such as municipality_0177256 fall through).
known_place as (
    select jurisdiction_id::text as jurisdiction_id from {{ ref('jurisdictions') }}
),

named_typed_place as (
    select state_code::text as state_code, name::text as name, jurisdiction_type::text as jurisdiction_type,
           min(jurisdiction_id::text) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    group by 1, 2, 3
    having count(*) = 1
),

named_place as (
    select state_code::text as state_code, name::text as name, min(jurisdiction_id::text) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    group by 1, 2
    having count(*) = 1
),

meetings as (
    select
        d.video_id,
        d.meeting_date,
        d.state_code,
        coalesce(d.state, case when y.state_code = d.state_code then y.state end) as state,
        coalesce(
            case when y.state_code = d.state_code and y.jurisdiction_name = d.jurisdiction_name
                 then yk.jurisdiction_id end,
            op.jurisdiction_id, nt.jurisdiction_id, np.jurisdiction_id
        )                                                                       as jurisdiction_id,
        d.jurisdiction_name
    from documents as d
    left join youtube as y on y.video_id = d.video_id
    left join known_place as yk on yk.jurisdiction_id = y.jurisdiction_id
    left join openpublica_place as op on op.video_id = d.video_id
    left join named_typed_place as nt
        on nt.state_code = d.state_code and nt.name = d.jurisdiction_name and nt.jurisdiction_type = d.jurisdiction_type
    left join named_place as np on np.state_code = d.state_code and np.name = d.jurisdiction_name

    union all

    select y.video_id, y.meeting_date, y.state_code, y.state, coalesce(yk2.jurisdiction_id, ynp.jurisdiction_id), y.jurisdiction_name
    from youtube as y
    left join known_place as yk2 on yk2.jurisdiction_id = y.jurisdiction_id
    left join named_place as ynp on ynp.state_code = y.state_code and ynp.name = y.jurisdiction_name
    where not exists (select 1 from documents as d where d.video_id = y.video_id)
),

keyed as (
    -- The foreign key to jurisdictions holds only for ids it knows; an unknown id is kept as a name-only row.
    select
        m0.video_id,
        coalesce(k.meeting_date, m0.meeting_date)       as meeting_date,
        m0.state_code,
        m0.state,
        kj.jurisdiction_id,
        m0.jurisdiction_name,
        coalesce(k.meeting_key, m0.video_id)            as meeting_key
    from meetings as m0
    left join known_jurisdiction as kj on kj.jurisdiction_id = m0.jurisdiction_id
    left join {{ ref('meeting_source_map') }} as k on k.source_id = m0.video_id
    where m0.meeting_date is not null
      -- #2030, every copy of a student event included (#3218).
      and not exists (
          select 1 from {{ ref('student_event_video') }} as sv
          where sv.video_id in (m0.video_id, coalesce(k.meeting_key, m0.video_id))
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
