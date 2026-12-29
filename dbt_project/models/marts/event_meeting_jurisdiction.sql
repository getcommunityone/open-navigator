{{
    config(
        materialized='table',
        indexes=[
          {'columns': ['jurisdiction_id'], 'type': 'btree'},
          {'columns': ['geoid'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'meetings', 'jurisdictions'],
        contract={'enforced': true},
        post_hook=["{{ guard_no_shrink() }}"]
    )
}}

/*
public.event_meeting_jurisdiction — exact meeting <-> jurisdiction lookup (#1158).

WHY: event_meeting and event_decision are protected_after_drop, append-only tables with no
jurisdiction_id or geoid column, so GET /api/decision/map could not link a decision pin to
/jurisdiction/{geoid}/meetings. This small additive mart attaches each event_meeting to its
jurisdiction using exact source keys only (never a name lookup).

PRECEDENCE (verified 0 disagreements between doc and recorded_meeting on dev 2026-12-19):
  1. event_meeting_document   — document already linked to event_meeting_id with a valid jurisdiction_id
  2. int_recorded_meeting     — source-placed / corrected recording matched by video_id (honors #4669)
  3. event_youtube_with_jurisdiction — YouTube recording matched by video_id
  4. civic_event                — the event's own jurisdiction_id (c1_event_id and video_id), kept only when its
                                  state, name and kind agree with the meeting and the body that met doesn't belong
                                  to another government (#5470). The AI reading's own id is not used.

GRAIN: one row per event_meeting_id that matches a row in jurisdictions via an exact key.
PK   : event_meeting_id (integer, FK -> event_meeting, enforced).
FK   : jurisdiction_id (text, FK -> jurisdictions, enforced).

SOURCE : event_meeting, event_meeting_document, int_recorded_meeting,
         event_youtube_with_jurisdiction, civic_event, jurisdictions.
TARGET : public.event_meeting_jurisdiction (served via publish_public_serving).
*/

with

doc_j as (
    select
        d.event_meeting_id,
        (array_agg(j.jurisdiction_id order by d.event_meeting_document_id))[1] as jurisdiction_id
    from {{ ref('event_meeting_document') }} d
    join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = d.jurisdiction_id
    where d.event_meeting_id is not null
    group by d.event_meeting_id
),

rm_j as (
    select distinct on (r.video_id)
        r.video_id,
        j.jurisdiction_id
    from {{ ref('int_recorded_meeting') }} r
    join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = r.jurisdiction_id
    where r.video_id is not null
    order by r.video_id, r.jurisdiction_id
),

yt_j as (
    select distinct on (y.video_id)
        y.video_id,
        j.jurisdiction_id
    from {{ ref('event_youtube_with_jurisdiction') }} y
    join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = y.jurisdiction_id
    where y.video_id is not null
    order by y.video_id, y.jurisdiction_id
),

-- The government civic_event itself holds for the recording (#5470), for meetings the three sources above miss.
civic_j as (
    select
        m.event_meeting_id,
        j.jurisdiction_id
    from {{ ref('event_meeting') }} m
    join {{ source('civic_core', 'civic_event') }} e
      on e.id = m.c1_event_id
     and position(m.video_id in e.video_url) > 0
    join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = e.jurisdiction_id
    where {{ civic_event_government_agrees('m', 'j') }}
      and not {{ civic_event_body_conflicts('m', 'j') }}
),

resolved as (
    select
        m.event_meeting_id,
        coalesce(dj.jurisdiction_id, rj.jurisdiction_id, yj.jurisdiction_id, cj.jurisdiction_id) as jurisdiction_id,
        case
            when dj.jurisdiction_id is not null then 'event_meeting_document'
            when rj.jurisdiction_id is not null then 'int_recorded_meeting'
            when yj.jurisdiction_id is not null then 'event_youtube_with_jurisdiction'
            when cj.jurisdiction_id is not null then 'civic_event'
        end as source
    from {{ ref('event_meeting') }} m
    left join doc_j dj on dj.event_meeting_id = m.event_meeting_id
    left join rm_j rj on rj.video_id = m.video_id
    left join yt_j yj on yj.video_id = m.video_id
    left join civic_j cj on cj.event_meeting_id = m.event_meeting_id
    where coalesce(dj.jurisdiction_id, rj.jurisdiction_id, yj.jurisdiction_id, cj.jurisdiction_id) is not null
)

select
    r.event_meeting_id::integer   as event_meeting_id,
    j.jurisdiction_id::text       as jurisdiction_id,
    j.geoid::text                 as geoid,
    j.state_code::text            as state_code,
    r.source::text                as source
from resolved r
join {{ ref('jurisdictions') }} j
  on j.jurisdiction_id = r.jurisdiction_id
