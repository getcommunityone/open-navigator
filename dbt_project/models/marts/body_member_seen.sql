{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'bodies', 'officials', 'api'],
    indexes=[
      {'columns': ['body_member_seen_id'], 'unique': True},
      {'columns': ['jurisdiction_id', 'body_name', 'member_name_key'], 'unique': True},
      {'columns': ['jurisdiction_id', 'last_seen'], 'type': 'btree'}
    ]
) }}

/*
    body_member_seen (#2482): officials seen at a body's meetings, read from the minutes or transcript.
    Grain: one row per jurisdiction x body (by body_name) x member (member_name_key). PK body_member_seen_id =
    md5(jurisdiction_id | body_name | member_name_key); the composite is also unique.

    Evidence is stg_bronze_meeting_attendance, which only holds titled members (never a resident or a self-introduced
    speaker). The attendance meeting_id is matched to meeting_body by any of its ids (meeting_body_id, video_id,
    platform_meeting_id, event_meeting_id); a meeting with no matched body, jurisdiction or date is left out, because
    the mart cannot say where or when the member was seen. first_seen / last_seen are meeting dates; title is the
    one used at the latest meeting. Nothing here makes anyone a member of a body (body_membership is unchanged).
    Design: web_docs/docs/development/officials-seen-in-meetings.md
*/

with meeting_ids as (
    select mb.meeting_body_id::text as meeting_id, mb.* from {{ ref('meeting_body') }} as mb
    union all
    select mb.video_id::text, mb.* from {{ ref('meeting_body') }} as mb where mb.video_id is not null
    union all
    select mb.platform_meeting_id::text, mb.* from {{ ref('meeting_body') }} as mb where mb.platform_meeting_id is not null
    union all
    select mb.event_meeting_id::text, mb.* from {{ ref('meeting_body') }} as mb where mb.event_meeting_id is not null
),

-- One body and date per attendance meeting_id (several id forms can hit the same meeting_body row).
meeting as (
    select distinct on (m.meeting_id)
        m.meeting_id, m.governing_body_id, m.jurisdiction_id, m.meeting_date
    from meeting_ids as m
    where m.meeting_date is not null
    order by m.meeting_id, m.meeting_date desc, m.meeting_body_id
),

seen as (
    select
        mt.jurisdiction_id,
        g.body_name,
        a.member_name_key,
        a.member_name,
        a.title,
        mt.meeting_date,
        mt.meeting_id
    from {{ ref('stg_bronze_meeting_attendance') }} as a
    join meeting as mt on mt.meeting_id = a.meeting_id
    join {{ ref('governing_body') }} as g on g.governing_body_id = mt.governing_body_id
    where g.body_name is not null
),

latest as (
    select distinct on (s.jurisdiction_id, s.body_name, s.member_name_key)
        s.jurisdiction_id, s.body_name, s.member_name_key, s.member_name, s.title
    from seen as s
    order by s.jurisdiction_id, s.body_name, s.member_name_key, s.meeting_date desc, s.meeting_id desc
),

agg as (
    select
        s.jurisdiction_id, s.body_name, s.member_name_key,
        min(s.meeting_date) as first_seen,
        max(s.meeting_date) as last_seen,
        count(distinct s.meeting_id) as meeting_count
    from seen as s
    group by s.jurisdiction_id, s.body_name, s.member_name_key
)

select
    md5(l.jurisdiction_id || '|' || l.body_name || '|' || l.member_name_key)::text as body_member_seen_id,
    l.jurisdiction_id::text                 as jurisdiction_id,
    j.state_code::text                      as state_code,
    j.state_name::text                      as state,
    l.body_name::text                       as body_name,
    l.member_name_key::text                 as member_name_key,
    l.member_name::text                     as member_name,
    l.title::text                           as title,
    agg.first_seen::date                    as first_seen,
    agg.last_seen::date                     as last_seen,
    agg.meeting_count::integer              as meeting_count
from latest as l
join agg on agg.jurisdiction_id = l.jurisdiction_id and agg.body_name = l.body_name
        and agg.member_name_key = l.member_name_key
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = l.jurisdiction_id
