{{ config(materialized='table') }}

-- A table, not a view: a rebuild of stg_city_event drops views on it from dbt's cache while preserve_dependent_views keeps
-- them, and the next build of such a view fails with "already exists" (#5780).

/*
    Public meetings on a government's own CivicPlus calendar (#5780), with the start time and place the entry prints.
    GRAIN: one row per entry and day (PK city_calendar_meeting_id), from each calendar's newest read only: a meeting
    taken off the calendar is not coming up. upcoming_meeting lists the ones we hold from nowhere else, and takes the
    time and place for the rest.
*/

with latest as (
    select city_calendar_id, max(fetched_at) as fetched_at
    from {{ ref('stg_city_event') }}
    where read_method = 'civicplus_list'
    group by 1
)

select distinct on (e.city_calendar_id, e.source_event_key)
    md5(e.city_calendar_id || '|' || e.source_event_key)            as city_calendar_meeting_id,
    c.jurisdiction_id,
    e.title                                                         as body_name,
    e.event_date                                                    as meeting_date,
    ltrim(to_char(e.start_time, 'HH12:MI AM'), '0')                 as meeting_time,
    -- "City Hall (Council Chamber), 56 Church Street, ..."; the address alone when the place already prints it.
    nullif(concat_ws(', ', e.location_text,
        case when position(lower(split_part(e.address_text, ',', 1)) in lower(coalesce(e.location_text, ''))) = 0
             then e.address_text end), '')                          as location,
    e.source_url,
    e.fetched_at
from {{ ref('stg_city_event') }} as e
join latest as l on l.city_calendar_id = e.city_calendar_id and l.fetched_at = e.fetched_at
join {{ ref('int_city_event_calendar') }} as c on c.city_calendar_id = e.city_calendar_id
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
where e.drop_reason = 'public_meeting'
  -- Some school districts share their town's website: only the school board's own meetings are the district's.
  and (j.jurisdiction_type <> 'school_district' or c.calendar_url ~* '\mk12\M' or e.title ~* '\m(schools?|education)\M')
order by e.city_calendar_id, e.source_event_key, e.raw_html_sha256
