{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['meeting_key'], 'unique': True},
            {'columns': ['video_id']},
            {'columns': ['jurisdiction_id', 'week_start']},
        ]
    )
}}

{%- set earliest_week = var('edition_earliest_week', '2006-01-02') -%}

/*
    int_weekly_edition__meeting: the recorded meetings a weekly edition counts (#3511).

    GRAIN: one row per meeting_key. PK: meeting_key.
    The same meetings recorded_meeting_year counts: int_recorded_meeting (one row per copy), keyed by
    meeting_source_map.meeting_key with the main copy first and dated by meeting_source_map.meeting_date (#3218),
    student events left out (#2030), no future dates (#472). Meetings dated before edition_earliest_week
    ({{ earliest_week }}) are treated as wrong source dates and left out. jurisdiction_id is null when the place
    doesn't resolve to jurisdictions; such meetings get no edition.
    video_url: the recording's link (the longest transcript's, else the YouTube catalog's, else the YouTube watch page
    of an 11-character YouTube id), for the main copy, else the copy the row came from.
*/

with keyed as (
    select
        r.video_id,
        coalesce(k.meeting_key, r.video_id)       as meeting_key,
        coalesce(k.meeting_date, r.meeting_date)  as meeting_date,
        r.jurisdiction_id,
        r.title
    from {{ ref('int_recorded_meeting') }} as r
    left join {{ ref('meeting_source_map') }} as k on k.source_id = r.video_id
    where not exists (
        select 1 from {{ ref('student_event_video') }} as sv
        where sv.video_id = r.video_id or sv.video_id = coalesce(k.meeting_key, r.video_id)
    )
),

recorded as (
    select distinct on (meeting_key) *
    from keyed
    where meeting_date is not null
      and meeting_date <= current_date
      and meeting_date >= '{{ earliest_week }}'::date
    order by meeting_key, (video_id = meeting_key) desc, video_id
),

transcript_url as (
    select distinct on (d.video_id) d.video_id, nullif(trim(d.video_url), '') as video_url
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript' and nullif(trim(d.video_url), '') is not null
    order by d.video_id, d.content_length desc nulls last
),

catalog_url as (
    select y.video_id, max(nullif(trim(y.video_url), '')) as video_url
    from {{ ref('event_youtube_with_jurisdiction') }} as y
    group by y.video_id
)

select
    r.meeting_key::text                                         as meeting_key,
    r.video_id::text                                            as video_id,
    r.meeting_date::date                                        as meeting_date,
    date_trunc('week', r.meeting_date)::date                    as week_start,
    r.jurisdiction_id::text                                     as jurisdiction_id,
    r.title::text                                               as title,
    coalesce(
        tk.video_url, ck.video_url, tv.video_url, cv.video_url,
        case when r.meeting_key ~ '^[A-Za-z0-9_-]{11}$' then 'https://www.youtube.com/watch?v=' || r.meeting_key end,
        case when r.video_id ~ '^[A-Za-z0-9_-]{11}$' then 'https://www.youtube.com/watch?v=' || r.video_id end
    )::text                                                     as video_url
from recorded as r
left join transcript_url as tk on tk.video_id = r.meeting_key
left join catalog_url as ck on ck.video_id = r.meeting_key
left join transcript_url as tv on tv.video_id = r.video_id
left join catalog_url as cv on cv.video_id = r.video_id
