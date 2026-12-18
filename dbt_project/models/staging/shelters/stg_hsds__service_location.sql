{{ config(
    materialized='table',
    post_hook=["analyze {{ this }}"],
) }}
/*
    Staging: services at a location from an Open Referral HSDS 3.0 feed (#2309).
    Source: bronze.bronze_hsds_record, landed by ingestion.shelters.hsds (feeds listed there;
    today Feed America, https://feedam.org, CC BY 4.0).
    Grain: one row per (source, service_id) at its location. A service at several locations
    keeps the first location (lowest service_at_location id); HSDS feeds we load are 1:1.

    A table, not a view: the JSONB unpacking makes the planner guess a few dozen rows for
    275k, and the mart's joins and point-in-polygon then take a nested-loop plan for hours.

    taxonomy_term_ids are the feed's own categories for the service (attributes with
    link_entity = 'service'). Coordinates at 0,0 or outside -90..90 / -180..180 are null.

    is_shared_point (#4281): another listing of the feed sits on exactly this point with a different street number, so the
    point stands for an area (Feed America uses the middle of the ZIP code), not for the address.
*/

with rec as (
    select source, resource, record_id, record as r, last_seen_at
    from {{ source('bronze', 'bronze_hsds_record') }}
),

services as (
    select source, record_id as service_id, r, last_seen_at
    from rec where resource = 'services'
),

sal as (
    select distinct on (source, r ->> 'service_id')
        source, r ->> 'service_id' as service_id, r ->> 'location_id' as location_id
    from rec where resource = 'service_at_location'
    order by source, r ->> 'service_id', record_id
),

locations as (
    select source, record_id as location_id, r
    from rec where resource = 'locations'
),

addresses as (
    select distinct on (source, r ->> 'location_id')
        source, r ->> 'location_id' as location_id, r
    from rec where resource = 'addresses'
    order by source, r ->> 'location_id', (r ->> 'address_type' = 'physical') desc, record_id
),

phones as (
    select distinct on (source, r ->> 'service_id')
        source, r ->> 'service_id' as service_id, nullif(btrim(r ->> 'number'), '') as phone
    from rec where resource = 'phones' and nullif(btrim(r ->> 'number'), '') is not null
    order by source, r ->> 'service_id', record_id
),

terms as (
    select
        source,
        r ->> 'link_id'                                         as service_id,
        array_agg(distinct r ->> 'taxonomy_term_id' order by r ->> 'taxonomy_term_id') as taxonomy_term_ids
    from rec
    where resource = 'attributes' and r ->> 'link_entity' = 'service' and r ->> 'taxonomy_term_id' is not null
    group by 1, 2
),

coords as (
    select
        l.source,
        l.location_id,
        case when btrim(l.r ->> 'latitude') ~ '^-?[0-9]+(\.[0-9]+)?$' then (l.r ->> 'latitude')::double precision end  as lat,
        case when btrim(l.r ->> 'longitude') ~ '^-?[0-9]+(\.[0-9]+)?$' then (l.r ->> 'longitude')::double precision end as lon
    from locations as l
),

listed as (
select
    s.source,
    s.service_id,
    sal.location_id,
    coalesce(nullif(btrim(s.r ->> 'name'), ''), nullif(btrim(l.r ->> 'name'), ''))      as name,
    nullif(btrim(s.r ->> 'description'), '')                                          as description,
    case when btrim(s.r ->> 'url') ~* '^https?://' then btrim(s.r ->> 'url') end      as website_url,
    nullif(btrim(s.r ->> 'status'), '')                                               as status,
    nullif(btrim(s.r ->> 'application_process'), '')                                  as application_process,
    nullif(btrim(concat_ws(' ', nullif(btrim(a.r ->> 'address_1'), ''), nullif(btrim(a.r ->> 'address_2'), ''))), '') as address,
    nullif(btrim(a.r ->> 'city'), '')                                                 as city,
    case when upper(btrim(a.r ->> 'state_province')) ~ '^[A-Z]{2}$' then upper(btrim(a.r ->> 'state_province')) end as state_code,
    case when btrim(a.r ->> 'postal_code') ~ '^[0-9]{5}' then left(btrim(a.r ->> 'postal_code'), 5) end as zip,
    p.phone,
    case when c.lat between -90 and 90 and c.lon between -180 and 180 and not (c.lat = 0 and c.lon = 0) then c.lat end as latitude,
    case when c.lat between -90 and 90 and c.lon between -180 and 180 and not (c.lat = 0 and c.lon = 0) then c.lon end as longitude,
    coalesce(t.taxonomy_term_ids, array[]::text[])                                    as taxonomy_term_ids,
    case when (s.r ->> 'last_modified') ~ '^(19|20)[0-9]{2}-' and pg_input_is_valid(s.r ->> 'last_modified', 'timestamp')
        then (s.r ->> 'last_modified')::timestamp end                                 as source_updated_at,
    s.last_seen_at
from services as s
left join sal on sal.source = s.source and sal.service_id = s.service_id
left join locations as l on l.source = s.source and l.location_id = sal.location_id
left join addresses as a on a.source = s.source and a.location_id = sal.location_id
left join coords as c on c.source = s.source and c.location_id = sal.location_id
left join phones as p on p.source = s.source and p.service_id = s.service_id
left join terms as t on t.source = s.source and t.service_id = s.service_id
where coalesce(nullif(btrim(s.r ->> 'status'), ''), 'active') = 'active'
),

shared_points as (
    select source, latitude, longitude
    from listed
    where latitude is not null and longitude is not null
    group by source, latitude, longitude
    having count(distinct substring(address from '^[0-9]+')) > 1
)

select
    listed.*,
    (sp.source is not null) as is_shared_point
from listed
left join shared_points as sp
    on sp.source = listed.source and sp.latitude = listed.latitude and sp.longitude = listed.longitude
