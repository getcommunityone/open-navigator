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
    The meetings come from int_topic_meeting_key (#3716), the source topic_place_meeting shares, so the county map
    counts the same meetings as this table:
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

with one_per_meeting as (
    -- #3716: the shared source, so topic_place_meeting counts the same meetings.
    select * from {{ ref('int_topic_meeting_key') }}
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
