{{ config(materialized='table', tags=['marts', 'city_event']) }}

/*
    city_event (#4397): one row per event on a city's own events page, per calendar, date and title.
    A card seen in several fetches is one event (title, date and range from the earliest fetch). A card that dropped
    off the page is kept with on_calendar = false.
    venue_id: set when the card links to a public venue's own website (matched by host to public_venue.website_url),
    so the show can be matched to that venue's own calendar; null otherwise. Nothing else is inferred: no location,
    no end time.
*/

with listing as (
    select * from {{ ref('stg_city_event') }} where event_date is not null
),

first_read as (
    select distinct on (city_calendar_id, source_event_key) *
    from listing
    order by city_calendar_id, source_event_key, fetched_at, raw_html_sha256
),

last_read as (
    select distinct on (city_calendar_id, source_event_key)
        city_calendar_id, source_event_key, ticket_url, linked_url, source_url
    from listing
    order by city_calendar_id, source_event_key, fetched_at desc, raw_html_sha256
),

seen as (
    select city_calendar_id, source_event_key,
        min(first_fetched_at) as first_seen_at, max(fetched_at) as last_seen_at
    from listing
    group by 1, 2
),

latest as (
    select city_calendar_id, max(fetched_at) as latest_fetch from listing group by 1
),

venue_host as (
    select venue_id,
        regexp_replace(lower(website_url), '^https?://(www\.)?([^/]+).*$', '\2') as host
    from {{ ref('public_venue') }}
    where website_url is not null
),

one_venue_per_host as (
    select host, min(venue_id) as venue_id from venue_host group by 1 having count(*) = 1
)

select
    md5(f.city_calendar_id || '|' || f.event_date::text || '|' || lower(regexp_replace(f.title, '\W+', ' ', 'g')))::text as city_event_id,
    f.city_calendar_id::text                 as city_calendar_id,
    c.jurisdiction_id::text                  as jurisdiction_id,
    c.state_code::text                       as state_code,
    c.state::text                            as state,
    c.operator::text                         as host_name,
    f.title::text                            as title,
    f.event_date::date                       as event_date,
    f.event_end_date::date                   as event_end_date,
    f.start_time::time                       as start_time,
    l.ticket_url::text                       as ticket_url,
    l.linked_url::text                       as linked_url,
    l.source_url::text                       as source_url,
    vh.venue_id::text                        as venue_id,
    s.first_seen_at::timestamp               as first_seen_at,
    s.last_seen_at::timestamp                as last_seen_at,
    (s.last_seen_at = lt.latest_fetch)::boolean as on_calendar
from first_read f
join {{ ref('city_event_calendar_seed') }} c on c.city_calendar_id = f.city_calendar_id
join seen s on s.city_calendar_id = f.city_calendar_id and s.source_event_key = f.source_event_key
join latest lt on lt.city_calendar_id = f.city_calendar_id
join last_read l on l.city_calendar_id = f.city_calendar_id and l.source_event_key = f.source_event_key
left join one_venue_per_host vh
    on vh.host = regexp_replace(lower(l.linked_url), '^https?://(www\.)?([^/]+).*$', '\2')
