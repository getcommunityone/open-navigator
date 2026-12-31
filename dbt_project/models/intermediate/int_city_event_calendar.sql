{{ config(materialized='table') }}

-- A table, not a view: a rebuild of stg_city_event drops views on it from dbt's cache while preserve_dependent_views keeps
-- them, and the next build of such a view fails with "already exists" (#5780).

/*
    Every city calendar we read, one row per calendar (PK city_calendar_id): the curated ones in
    city_event_calendar_seed (#4397), and each CivicPlus government calendar with at least one entry read (#5780,
    city_calendar_id = 'civicplus:' || jurisdiction_id).
*/

select
    city_calendar_id::text   as city_calendar_id,
    jurisdiction_id::text    as jurisdiction_id,
    operator::text           as operator,
    website_url::text        as website_url,
    calendar_url::text       as calendar_url,
    read_method::text        as read_method
from {{ ref('city_event_calendar_seed') }}

union all

select
    e.city_calendar_id,
    j.jurisdiction_id::text,
    j.name::text,
    coalesce(j.website_url, regexp_replace(e.calendar_url, '/calendar\.aspx$', ''))::text,
    e.calendar_url,
    e.read_method
from (
    select distinct on (city_calendar_id) city_calendar_id, listing_url as calendar_url, read_method
    from {{ ref('stg_city_event') }}
    where read_method = 'civicplus_list'
    order by city_calendar_id, fetched_at desc
) as e
join {{ ref('jurisdictions') }} as j on 'civicplus:' || j.jurisdiction_id = e.city_calendar_id
