/*
    Staging: HRSA health center service sites, FQHCs and look-alikes (#2285).
    Source: https://data.hrsa.gov/ "Health Center Service Delivery and Look-Alike Sites",
    via ingestion.shelters.hrsa. Public U.S. government data.
    Grain: one row per site in the newest load (site_key = BPHC assigned number).
    HRSA's X/Y coordinates are longitude/latitude (WGS 84).
*/

with src as (
    select * from {{ source('bronze', 'bronze_hrsa_health_center_site') }}
),

newest as (
    select max(last_seen_at) as last_seen_at from src
)

select
    s.site_key,
    nullif(btrim(s.record ->> 'Site Name'), '')                                  as name,
    nullif(btrim(s.record ->> 'Health Center Name'), '')                         as health_center_name,
    nullif(btrim(s.record ->> 'Health Center Type'), '')                         as health_center_type,
    nullif(btrim(s.record ->> 'Health Center Service Delivery Site Location Setting Description'), '') as location_setting,
    nullif(btrim(s.record ->> 'Site Address'), '')                               as address,
    nullif(btrim(s.record ->> 'Site City'), '')                                  as city,
    case when upper(btrim(s.record ->> 'Site State Abbreviation')) ~ '^[A-Z]{2}$'
        then upper(btrim(s.record ->> 'Site State Abbreviation')) end            as state_code,
    case when btrim(s.record ->> 'Site Postal Code') ~ '^[0-9]{5}'
        then left(btrim(s.record ->> 'Site Postal Code'), 5) end                 as zip,
    nullif(btrim(s.record ->> 'Site Telephone Number'), '')                      as phone,
    case
        when btrim(s.record ->> 'Site Web Address') ~* '^https?://' then btrim(s.record ->> 'Site Web Address')
        when btrim(s.record ->> 'Site Web Address') ~* '^www\.' then 'https://' || btrim(s.record ->> 'Site Web Address')
    end                                                                          as website_url,
    case when btrim(s.record ->> 'Geocoding Artifact Address Primary Y Coordinate') ~ '^-?[0-9]+(\.[0-9]+)?$'
        then (s.record ->> 'Geocoding Artifact Address Primary Y Coordinate')::double precision end as latitude,
    case when btrim(s.record ->> 'Geocoding Artifact Address Primary X Coordinate') ~ '^-?[0-9]+(\.[0-9]+)?$'
        then (s.record ->> 'Geocoding Artifact Address Primary X Coordinate')::double precision end as longitude,
    nullif(btrim(s.record ->> 'State and County Federal Information Processing Standard Code'), '') as county_fips,
    s.source_url,
    s.first_seen_at,
    s.last_seen_at
from src as s
cross join newest as n
where s.last_seen_at = n.last_seen_at
