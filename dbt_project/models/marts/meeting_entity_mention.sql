{{ config(materialized='table', tags=['marts', 'places'], indexes=[{'columns': ['meeting_key']}, {'columns': ['name']}]) }}

/*
meeting_entity_mention (#4321, #5463): one row per (meeting, organization or public figure it mentions).

Full names are for officials, public figures and leaders of organizations only (owner, 2026-12-28); the reader keeps no
one else. Quotes are the transcript's own words, so whatever serves them redacts private names as for any transcript.
*/

with refs as (
    select * from {{ source('bronze', 'bronze_meeting_reference') }} where is_current
),

meetings as (
    select d.video_id, d.state_code, d.state, d.jurisdiction_name, d.event_title, d.video_url,
        case when o.meeting_id is null or o.meeting_date_source = 'spoken' or o.meeting_date_confidence = 'high'
             then d.event_date end as meeting_date
    from {{ ref('event_documents') }} d
    left join {{ ref('meeting_openpublica') }} o on d.video_id = 'openpublica:' || o.meeting_id
    where d.document_type = 'transcript'
      and d.video_id in (select meeting_key from refs)
      and not exists (
          select 1 from {{ ref('meeting_video_kind') }} k where k.video_id = d.video_id and not k.is_public_meeting
      )
)

select
    md5(r.meeting_key || '|' || r.reference_kind || '|' || r.reference_norm) as meeting_entity_mention_id,
    r.meeting_key,
    r.reference_kind,
    r.reference_norm,
    r.name,
    r.type_code,
    r.title,
    r.organization_name,
    r.meeting_role,
    r.quote,
    r.start_seconds,
    m.state_code::text as state_code,
    m.state::text as state,
    m.jurisdiction_name::text as jurisdiction_name,
    m.meeting_date::date as meeting_date,
    m.event_title::text as meeting_title,
    m.video_url::text as video_url
from refs r
join meetings m on m.video_id = r.meeting_key
