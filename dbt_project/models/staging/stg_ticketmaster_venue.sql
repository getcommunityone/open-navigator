{{ config(materialized='view') }}

/*
    Staging: Ticketmaster venues found by searching for our public venues by name (#4556), typed from
    bronze.bronze_ticketmaster_venue. One row per (venue_id, ticketmaster_venue_id).
*/

select
    venue_id::text                              as venue_id,
    ticketmaster_venue_id::text                 as ticketmaster_venue_id,
    nullif(btrim(name), '')::text               as name,
    nullif(btrim(address), '')::text            as address,
    nullif(btrim(city), '')::text               as city,
    upper(nullif(btrim(state_code), ''))::text  as state_code,
    nullif(btrim(postal_code), '')::text        as postal_code,
    latitude::double precision                  as latitude,
    longitude::double precision                 as longitude,
    fetched_at::timestamptz                     as fetched_at
from {{ source('bronze', 'bronze_ticketmaster_venue') }}
