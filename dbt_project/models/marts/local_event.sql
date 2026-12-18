{{
  config(
    materialized='table',
    tags=['marts', 'local_event', 'serving'],
    indexes=[{'columns': ['jurisdiction_id', 'event_date'], 'type': 'btree'}, {'columns': ['state_code', 'event_date'], 'type': 'btree'}]
  )
}}

/*
    Mart: local_event (#4223, contract from #4329): things to go to in a place, one row per host, date and title.

    Sources: venue_event (shows at public venues, from the venue's own calendar), ticketmaster_event (Ticketmaster
    shows at the same public venues only, #4556), city_event (a city's own events page, #4397) and organization_event (events nonprofits
    publish on their own sites). Public meetings never come here: they stay under Meetings (owner, 2026-12-16).

    PK  local_event_id = md5(host_kind | the source table's own key).
    FK  jurisdiction_id -> jurisdictions; null when a nonprofit's city matches no city or town we know.
    FK  master_org_id -> mdm_organization; null for a venue or a city.

    Nothing is inferred here. A show that dropped off its venue's calendar is left out. The API shows event_date >= today.
*/

with city as (
    -- A nonprofit's city, matched by name within its state; a city wins over a town of the same name.
    select distinct on (state_code, lower(name))
        state_code, lower(name) as city_key, jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town') and is_government
    order by state_code, lower(name), jurisdiction_type, jurisdiction_id
)

select
    md5('venue|' || v.venue_event_id)::text   as local_event_id,
    'venue'::text                             as host_kind,
    p.venue_name::text                        as host_name,
    null::text                                as master_org_id,
    v.jurisdiction_id::text                   as jurisdiction_id,
    v.state_code::text                        as state_code,
    v.state::text                             as state,
    v.title::text                             as title,
    v.event_date::date                        as event_date,
    null::date                                as event_end_date,
    v.date_inferred::boolean                  as date_inferred,
    to_char(v.start_time, 'HH24:MI')::text    as start_time,
    p.venue_name::text                        as location,
    v.ticket_url::text                        as ticket_url,
    v.source_url::text                        as source_url,
    v.last_seen_at::timestamptz               as fetched_at
from {{ ref('venue_event') }} as v
inner join {{ ref('public_venue') }} as p on p.venue_id = v.venue_id
where v.on_calendar and v.source_url is not null

union all

select
    md5('nonprofit|' || o.organization_event_id)::text,
    'nonprofit'::text,
    o.org_name::text,
    o.master_org_id::text,
    c.jurisdiction_id::text,
    o.state_code::text,
    o.state::text,
    o.title::text,
    o.event_date::date,
    null::date,
    false,
    substring(o.event_time from '^([0-2][0-9]:[0-5][0-9])')::text,
    o.location::text,
    null::text,
    o.event_url::text,
    o.fetched_at::timestamptz
from {{ ref('organization_event') }} as o
inner join {{ ref('mdm_organization_nonprofit') }} as n on n.master_org_id = o.master_org_id
left join city as c on c.state_code = o.state_code and c.city_key = lower(o.city)
-- NTEE X is religion: AGENTS.md lists no worship services, classes or fundraisers, and a title can't rule those out.
where coalesce(n.ntee_code, '') not like 'X%'

union all

-- City calendars (#4397): the city's own events page. A show on a public venue's own calendar on the same day is
-- served once, from the venue (it carries the venue's times and ticket link); a card that links to a venue names it
-- as the location, a calendar-widget entry (#4426, kept rows only) its printed place, otherwise it is left empty.
select
    md5('city|' || ce.city_event_id)::text,
    'city'::text,
    ce.host_name::text,
    null::text,
    ce.jurisdiction_id::text,
    ce.state_code::text,
    ce.state::text,
    ce.title::text,
    ce.event_date::date,
    ce.event_end_date::date,
    false,
    to_char(ce.start_time, 'HH24:MI')::text,
    coalesce(pv.venue_name, ce.location_text)::text,
    ce.ticket_url::text,
    ce.source_url::text,
    ce.last_seen_at::timestamptz
from {{ ref('city_event') }} as ce
left join {{ ref('public_venue') }} as pv on pv.venue_id = ce.venue_id
where ce.on_calendar
  and not exists (
      select 1 from {{ ref('venue_event') }} as ve
      where ve.venue_id = ce.venue_id and ve.event_date = ce.event_date and ve.on_calendar
  )

union all

-- Ticketmaster (#4556): only events at our public venues (owner, 2026-12-18: never a business), still listed by the
-- venue's latest read, with a known date and not canceled or postponed; never an add-on (parking, VIP) or a religious,
-- fundraiser or political listing. On a day the venue's own calendar, or the city's calendar at that venue, lists an
-- event there, that calendar is served instead.
select
    md5('ticketmaster|' || t.ticketmaster_event_id)::text,
    'ticketmaster'::text,
    t.venue_name::text,
    null::text,
    t.jurisdiction_id::text,
    t.state_code::text,
    t.state::text,
    t.name::text,
    t.local_date::date,
    null::date,
    false,
    t.local_time::text,
    t.venue_name::text,
    t.event_url::text,
    t.event_url::text,
    t.fetched_at::timestamptz
from (
    -- Ticketmaster keeps more than one record for some buildings: the same show at the same venue on the same day is
    -- served once.
    select t.*, row_number() over (
        partition by t.venue_id, t.local_date, lower(btrim(t.name)) order by t.ticketmaster_event_id
    ) as same_show_rank
    from {{ ref('ticketmaster_event') }} as t
    where t.is_public_venue
      and t.on_latest_read
      and not t.is_add_on
      and not t.is_left_out_kind
      and t.local_date is not null
      and not t.date_tbd
      and t.event_url is not null
      and coalesce(t.status_code, '') not in ('canceled', 'cancelled', 'postponed')
) as t
where t.same_show_rank = 1
  and not exists (
      select 1 from {{ ref('venue_event') }} as ve
      where ve.venue_id = t.venue_id and ve.event_date = t.local_date and ve.on_calendar
  )
  and not exists (
      select 1 from {{ ref('city_event') }} as ce
      where ce.venue_id = t.venue_id and ce.event_date = t.local_date and ce.on_calendar
  )
