{{ config(materialized='table', tags=['marts', 'venue_event']) }}

/*
    venue_event (#3380): one row per event at a public venue on a date, read from the venue's own calendar.
    A listing seen in several fetches is one event: event_date and title come from the earliest fetch (the year of a
    date printed without one is inferred nearest the listing), first_seen_at / last_seen_at span all fetches.
    A show that dropped off the calendar is kept with on_calendar = false (on_calendar: seen in the venue's latest fetch).
    performer is the title: the venue prints the headliner as the title (support acts stay in bronze subtitle).
    ticket_vendor comes from the ticket link's host; the link is never fetched.
*/

with listing as (
    select * from {{ ref('stg_venue_event') }} where event_date is not null
),

first_read as (
    select distinct on (venue_id, source_event_key) *
    from listing
    order by venue_id, source_event_key, fetched_at, raw_html_sha256
),

seen as (
    select
        venue_id, source_event_key,
        min(first_fetched_at) as first_seen_at,
        max(fetched_at) as last_seen_at
    from listing
    group by 1, 2
),

latest as (
    select venue_id, max(fetched_at) as latest_fetch from listing group by 1
),

last_read as (
    select distinct on (venue_id, source_event_key) venue_id, source_event_key, ticket_url, source_url
    from listing
    order by venue_id, source_event_key, fetched_at desc, raw_html_sha256
)

select
    md5(f.venue_id || '|' || f.event_date::text || '|' || lower(regexp_replace(f.title, '\W+', ' ', 'g')))::text as venue_event_id,
    f.venue_id::text                         as venue_id,
    v.jurisdiction_id::text                  as jurisdiction_id,
    v.state_code::text                       as state_code,
    v.state::text                            as state,
    f.title::text                            as title,
    f.title::text                            as performer,
    f.event_date::date                       as event_date,
    f.date_inferred::boolean                 as date_inferred,
    f.gates_time::time                       as gates_time,
    f.start_time::time                       as start_time,
    l.ticket_url::text                       as ticket_url,
    case
        when l.ticket_url ~* '(^|[/.])ticketmaster\.com' then 'Ticketmaster'
        when l.ticket_url ~* '(^|[/.])livenation\.com' then 'Live Nation'
        when l.ticket_url ~* '(^|[/.])axs\.com' then 'AXS'
        when l.ticket_url ~* '(^|[/.])etix\.com' then 'Etix'
        when l.ticket_url ~* '(^|[/.])eventbrite\.com' then 'Eventbrite'
        when l.ticket_url is not null then 'Other'
    end::text                                as ticket_vendor,
    l.source_url::text                       as source_url,
    s.first_seen_at::timestamp               as first_seen_at,
    s.last_seen_at::timestamp                as last_seen_at,
    (s.last_seen_at = lt.latest_fetch)::boolean as on_calendar
from first_read f
join {{ ref('public_venue') }} v on v.venue_id = f.venue_id
join seen s on s.venue_id = f.venue_id and s.source_event_key = f.source_event_key
join latest lt on lt.venue_id = f.venue_id
join last_read l on l.venue_id = f.venue_id and l.source_event_key = f.source_event_key
