{{ config(materialized='ephemeral') }}

/*
    int_topic_meeting_key — the meetings each topic is found in, one row per (topic_id, meeting_key) (#3716).

    The one source for a topic's meetings, shared by topic_meeting_year (the count the site shows, #3176) and
    topic_place_meeting (the county map and topic_place_reading's meets_floor), so the two count the same meetings:
    - `data-centers` reads `data_center_meeting_mention`, without the meetings `data_center_meeting_lean` marks
      `excluded_no_item` (#2997).
    - Every other topic reads `int_transcript_keyword_topic` joined to the canonical transcript in `event_documents`.
    - One meeting, one row (#3218): meeting_source_map's meeting_key, the main copy first (video_id = meeting_key), so
      a meeting is placed where its YouTube copy is. The date is meeting_source_map.meeting_date when known.
    - Undated and future-dated meetings are left out (#472); student-event recordings are left out (#2030).

    Ephemeral: inlined into both models as a CTE, never built as a table of its own.

    COLUMNS: topic_id, video_id (the copy kept), meeting_key, state_code, state, jurisdiction_name, event_date.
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

select topic_id, video_id, meeting_key, state_code, state, jurisdiction_name, event_date
from one_per_meeting
where event_date <= current_date
