{{
  config(
    materialized='table',
    tags=['marts', 'venue_event', 'ticketmaster']
  )
}}

/*
    Mart: ticketmaster_event (#4556): Ticketmaster events at our public venues, one row per event.
    PK  ticketmaster_event_id.
    FK  venue_id -> public_venue (null if the venue's match was later withdrawn; is_public_venue is then false and the
        event is not served).
    FK  jurisdiction_id -> jurisdictions.
    on_latest_read: the venue's latest read still listed it. Only events with is_public_venue and on_latest_read reach
    local_event.
*/

with matched as (
    select distinct on (ticketmaster_venue_id) ticketmaster_venue_id, venue_id
    from {{ ref('public_venue_ticketmaster') }}
    order by ticketmaster_venue_id, match_rule desc, venue_id
)

select
    e.ticketmaster_event_id::text      as ticketmaster_event_id,
    e.name::text                       as name,
    e.event_url::text                  as event_url,
    e.local_date::date                 as local_date,
    e.local_time::text                 as local_time,
    e.date_tbd::boolean                as date_tbd,
    e.status_code::text                as status_code,
    e.classification_segment::text     as classification_segment,
    e.ticketmaster_venue_id::text      as ticketmaster_venue_id,
    p.venue_id::text                   as venue_id,
    p.venue_name::text                 as venue_name,
    p.jurisdiction_id::text            as jurisdiction_id,
    p.state_code::text                 as state_code,
    p.state::text                      as state,
    (p.venue_id is not null)::boolean  as is_public_venue,
    e.on_latest_read::boolean          as on_latest_read,
    e.fetched_at::timestamptz          as fetched_at
from {{ ref('stg_ticketmaster_event') }} as e
left join matched as m on m.ticketmaster_venue_id = e.ticketmaster_venue_id
left join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
where e.name is not null
