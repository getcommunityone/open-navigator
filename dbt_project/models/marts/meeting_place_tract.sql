{{ config(materialized='table', tags=['marts', 'places'], indexes=[{'columns': ['tract_geoid']}, {'columns': ['meeting_key']}]) }}

/*
meeting_place_tract (#5463): one row per (meeting, place it mentions), with the census tract.

A private home arrives from bronze with its tract and nothing else (llm.mentions.referenced.places). Any other place
takes the tract of the block group that holds its geocoded point, in the meeting's own state. No point, or a point in
no polygon, means no tract; a city or county center is never used. Only meetings in event_documents (junk channels
already out) that no screen marked as not a public meeting.
*/

with places as (
    select * from {{ source('bronze', 'bronze_meeting_place') }} where is_current
),

meetings as (
    select d.video_id, d.state_code, d.state, d.jurisdiction_name, d.event_title, d.video_url,
        -- Open Publica's own dates are often wrong: only a spoken or high-confidence one is shown.
        case when o.meeting_id is null or o.meeting_date_source = 'spoken' or o.meeting_date_confidence = 'high'
             then d.event_date end as meeting_date
    from {{ ref('event_documents') }} d
    left join {{ ref('meeting_openpublica') }} o on d.video_id = 'openpublica:' || o.meeting_id
    where d.document_type = 'transcript'
      and d.video_id in (select meeting_key from places)
      and not exists (
          select 1 from {{ ref('meeting_video_kind') }} k where k.video_id = d.video_id and not k.is_public_meeting
      )
),

points as (
    select geocode_key, latitude, longitude
    from {{ source('bronze', 'place_geocode_cache') }}
    where geocode_status = 'ok'
)

select
    md5(p.meeting_key || '|' || p.place_norm) as meeting_place_tract_id,
    p.meeting_key,
    p.place_norm,
    p.place_name,
    p.place_type,
    p.is_private_home,
    case when p.is_private_home then p.tract_geoid else left(bg.geoid, 11) end as tract_geoid,
    case when p.is_private_home then p.block_group_geoid else bg.geoid end::text as block_group_geoid,
    p.item_label,
    p.event_decision_id,
    case when not p.is_private_home then p.quote end as quote,
    case when not p.is_private_home then p.start_seconds end as start_seconds,
    m.state_code::text as state_code,
    m.state::text as state,
    m.jurisdiction_name::text as jurisdiction_name,
    m.meeting_date::date as meeting_date,
    m.event_title::text as meeting_title,
    m.video_url::text as video_url
from places p
join meetings m on m.video_id = p.meeting_key
left join points c
    on not p.is_private_home
   and c.geocode_key = lower(regexp_replace(trim(p.geocode_query), '\s+', ' ', 'g'))
left join lateral (
    select b.geoid
    from {{ source('bronze', 'bronze_census_block_group') }} b
    where st_contains(b.geom, st_setsrid(st_makepoint(c.longitude, c.latitude), 4326))
      and b.state_code = m.state_code
    order by b.vintage desc
    limit 1
) bg on true
