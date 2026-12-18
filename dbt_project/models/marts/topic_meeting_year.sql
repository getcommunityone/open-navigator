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

    #1292: the per-meeting rows (every step below up to one row per topic and meeting) live in topic_meeting, so the
    Overview's meetings list adds up to this count by construction.

    One meeting, one count (#3218): each row carries meeting_source_map's meeting_key, one row is kept per topic and
    key (the main copy first, so a meeting is placed where its YouTube copy is), and meetings counts distinct keys. The
    date is meeting_source_map.meeting_date, as in recorded_meeting_year, so the share's two sides agree.

    Undated and future-dated meetings (`> current_date`) are left out (#472).
    `state_code` and `jurisdiction_name` are trimmed and null-normalized before
    grouping so NULL and '' never collide in the MD5 primary key.
*/

select
    md5(
        m.topic_id::text || '|' || coalesce(m.state_code, '') || '|'
        || coalesce(m.jurisdiction_name, '') || '|' || m.meeting_year::text
    )::text                                         as topic_meeting_year_id,
    m.topic_id::integer                               as topic_id,
    m.state_code::text                                as state_code,
    max(m.state)::text                                as state,
    m.jurisdiction_name::text                         as jurisdiction_name,
    m.meeting_year::integer                           as meeting_year,
    count(distinct m.meeting_key)::integer            as meetings,
    max(m.meeting_date)::date                         as latest_meeting_date,
    -- #2559: mentions per meeting = mentions of the topic's phrases / the meetings counted, among the meetings that
    -- discussed it. Only meetings int_transcript_keyword_topic_mentions has counted are in either side, so a backlog
    -- never reads as zero mentions; null when none is counted. Pair with the share, never alone (trend-measures.md).
    count(distinct m.meeting_key) filter (where x.n_mentions is not null)::integer as mentions_counted_meetings,
    coalesce(sum(x.n_mentions), 0)::bigint          as mentions_total,
    round(
        sum(x.n_mentions)::numeric / nullif(count(x.n_mentions), 0), 3
    )::numeric(12, 3)                               as mentions_per_meeting
from {{ ref('topic_meeting') }} as m
left join {{ ref('int_transcript_keyword_topic_mentions') }} as x
    on x.video_id = m.video_id and x.topic_id = m.topic_id::text
group by m.topic_id, m.state_code, m.jurisdiction_name, m.meeting_year
