{{ config(
    materialized='table',
    tags=['marts', 'places'],
    indexes=[
        {'columns': ['tract_geoid']},
        {'columns': ['block_group_geoid']},
        {'columns': ['block_geoid']},
        {'columns': ['event_decision_id']},
        {'columns': ['meeting_key']},
    ]
) }}

/*
meeting_place_tract (#5463, #5580): one row per (meeting, place it mentions), with census tract, block group, and
2020 census block.

A private home arrives from bronze with its tract and block group and nothing else (llm.mentions.referenced.places,
#5560) — it never carries a block. Any other place takes the block group (and tract) that holds its geocoded point in the
meeting's own state, plus its 15-digit 2020 block GEOID from place_geocode_cache when consistent with that in-state
block group. No point, or a point in no polygon, means no tract/block; a city or county center is never used. Only
meetings in event_documents (junk channels already out) that no screen marked as not a public meeting.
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
    select geocode_key, latitude, longitude, block_geoid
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
    case when p.is_private_home then p.tract_geoid else bg.tract_geoid end as tract_geoid,
    case when p.is_private_home then p.block_group_geoid else bg.block_group_geoid end::text as block_group_geoid,
    case
        when not p.is_private_home
         and c.block_geoid ~ '^[0-9]{15}$'
         and left(c.block_geoid, 12) = bg.block_group_geoid
        then c.block_geoid
    end as block_geoid,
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
    select left(b.geoid, 11) as tract_geoid, b.geoid as block_group_geoid
    from {{ source('bronze', 'bronze_census_block_group') }} b
    where st_contains(b.geom, st_setsrid(st_makepoint(c.longitude, c.latitude), 4326))
      and b.state_code = m.state_code
    order by b.vintage desc
    limit 1
) bg on true
