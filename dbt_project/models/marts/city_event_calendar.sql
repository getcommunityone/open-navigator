{{ config(materialized='table', tags=['marts', 'city_event']) }}

/*
    city_event_calendar (#4397): the registry of city event calendar sites we read, one row per calendar, with when
    it was last read and how many events it lists now. From int_city_event_calendar: the curated seed, and the CivicPlus
    government calendars (#5780).
*/

with read as (
    select city_calendar_id, max(fetched_at) as last_read_at from {{ ref('stg_city_event') }} group by 1
),

listed as (
    select s.city_calendar_id, count(distinct s.source_event_key) as events_listed
    from {{ ref('stg_city_event') }} s
    join read r on r.city_calendar_id = s.city_calendar_id and r.last_read_at = s.fetched_at
    where s.event_date is not null and s.kept
    group by 1
)

select
    c.city_calendar_id::text                 as city_calendar_id,
    c.jurisdiction_id::text                  as jurisdiction_id,
    j.state_code::text                       as state_code,
    j.state_name::text                       as state,
    c.operator::text                         as operator,
    c.website_url::text                      as website_url,
    c.calendar_url::text                     as calendar_url,
    c.read_method::text                      as read_method,
    r.last_read_at::timestamp                as last_read_at,
    coalesce(l.events_listed, 0)::integer    as events_listed
from {{ ref('int_city_event_calendar') }} c
join {{ ref('jurisdictions') }} j on j.jurisdiction_id = c.jurisdiction_id
left join read r on r.city_calendar_id = c.city_calendar_id
left join listed l on l.city_calendar_id = c.city_calendar_id
