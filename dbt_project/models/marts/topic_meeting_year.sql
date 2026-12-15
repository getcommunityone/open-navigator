{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'topics', 'serving'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['meeting_year', 'topic_id'], 'type': 'btree'},
            {'columns': ['state_code', 'meeting_year'], 'type': 'btree'}
        ]
    )
}}

/*
    Meetings per topic, government and calendar year (#1361): the numerator for
    Browse all topics (`GET /api/topics/yoy`), covering every topic in
    `civicsearch_topic` (both curated stories and CivicSearch major topics).

    GRAIN: one row per (topic_id, state_code, jurisdiction_name, meeting_year).
    - `data-centers` reads `data_center_meeting_mention` (distinct video_id),
      matching the Data Center Story's timeline and map, without the meetings
      `data_center_meeting_lean` marks `excluded_no_item` (#2997).
    - Every other topic reads `int_transcript_keyword_topic` joined to the
      canonical transcript in `event_documents` (longest transcript with
      `content_tsv`), so curated topics match `topic_transcript_link` and
      CivicSearch topics count their `>= 2` multi-word phrase hits without
      requiring a curated-only `topic_transcript_link` build.

    One meeting, one count (#3218): each row carries meeting_source_map's meeting_key, one row is kept per topic and
    key (the main copy first, so a meeting is placed where its YouTube copy is), and meetings counts distinct keys. The
    date is meeting_source_map.meeting_date, as in recorded_meeting_year, so the share's two sides agree.

    Undated and future-dated meetings (`> current_date`) are left out (#472).
    `state_code` and `jurisdiction_name` are trimmed and null-normalized before
    grouping so NULL and '' never collide in the MD5 primary key.
*/

with dc_topic as (
    select topic_id
    from {{ ref('civicsearch_topic') }}
    where query_id = 'data-centers'
    limit 1
),

dc_meetings as (
    select distinct on (m.video_id)
        dc.topic_id::integer                   as topic_id,
        m.video_id,
        nullif(trim(m.state_code), '')         as state_code,
        nullif(trim(m.state), '')              as state,
        nullif(trim(m.jurisdiction_name), '')  as jurisdiction_name,
        m.meeting_date                         as event_date
    from {{ ref('data_center_meeting_mention') }} m
    cross join dc_topic dc
    where m.meeting_date is not null
      and m.meeting_date <= current_date
      -- #2997: a meeting Jev read in full and found no data center item leaves the counts, as on the story (#2987).
      and not exists (
          select 1 from {{ ref('data_center_meeting_lean') }} as l
          where l.video_id = m.video_id and l.excluded_no_item
      )
    order by m.video_id, m.meeting_date desc
),

doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_date,
        nullif(trim(d.state_code), '') as state_code,
        nullif(trim(d.state), '')      as state
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
    order by d.video_id, d.content_length desc nulls last
),

other_meetings as (
    select
        c.topic_id::integer                   as topic_id,
        k.video_id,
        nullif(trim(k.state_code), '')        as state_code,
        case when d.state_code = nullif(trim(k.state_code), '') then d.state end as state,
        nullif(trim(k.jurisdiction_name), '') as jurisdiction_name,
        d.event_date
    from {{ ref('int_transcript_keyword_topic') }} k
    join doc d
        on d.video_id = k.video_id
    join {{ ref('civicsearch_topic') }} c
        on c.topic_id = k.topic_id::integer
    where c.topic_id is distinct from (select topic_id from dc_topic)
),

all_meetings as (
    select * from dc_meetings
    union all
    select * from other_meetings
),

keyed as (
    select
        m.topic_id,
        m.video_id,
        -- A merged copy is placed where its main copy is, so the topic count and recorded_meeting_year's denominator
        -- land under the same place even when only the Open Publica copy is linked to the topic.
        case when km.source_id is not null then km.state_code else m.state_code end               as state_code,
        case when km.source_id is not null then coalesce(km.state, m.state) else m.state end      as state,
        case when km.source_id is not null then km.jurisdiction_name else m.jurisdiction_name end as jurisdiction_name,
        coalesce(k.meeting_date, m.event_date)  as event_date,
        coalesce(k.meeting_key, m.video_id)     as meeting_key
    from all_meetings as m
    left join {{ ref('meeting_source_map') }} as k on k.source_id = m.video_id
    left join {{ ref('meeting_source_map') }} as km on km.source_id = k.meeting_key and k.meeting_key <> m.video_id
    -- #2030: keep student-event ceremonies out of precomputed topic counts (AGENTS.md, Minors and students), every
    -- copy of one included (#3218).
    -- #3697: two plain NOT EXISTS, not one with IN (a, b): the planner can hash these, and IN left it guessing 1 row.
    where not exists (
        select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m.video_id
    )
      and not exists (
        select 1 from {{ ref('student_event_video') }} as sv
        where sv.video_id = coalesce(k.meeting_key, m.video_id)
    )
),

-- #3218: one row per topic and meeting, the main copy first.
one_per_meeting as (
    select distinct on (topic_id, meeting_key) *
    from keyed
    order by topic_id, meeting_key, (video_id = meeting_key) desc, video_id
)

select
    md5(
        topic_id::text || '|' || coalesce(state_code, '') || '|'
        || coalesce(jurisdiction_name, '') || '|' || extract(year from event_date)::int::text
    )::text                                         as topic_meeting_year_id,
    topic_id::integer                               as topic_id,
    state_code::text                                as state_code,
    max(state)::text                                as state,
    jurisdiction_name::text                         as jurisdiction_name,
    extract(year from event_date)::integer          as meeting_year,
    count(distinct meeting_key)::integer            as meetings,
    max(event_date)::date                           as latest_meeting_date
from one_per_meeting as m
where m.event_date <= current_date
group by m.topic_id, m.state_code, m.jurisdiction_name, extract(year from m.event_date)
