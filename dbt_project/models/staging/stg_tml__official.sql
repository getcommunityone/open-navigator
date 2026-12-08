{{ config(materialized='view') }}

/*
    Staging: Texas city officials from the Texas Municipal League directory (https://directory.tml.org/), #2520.

    Sources (landed by ingestion.tml.directory):
      bronze.bronze_tml_city      (one row per city profile)
      bronze.bronze_tml_official  (one row per city x individual x title)

    GRAIN: one row per (tml_city_id, tml_individual_id, title). The directory lists current officeholders, so
    is_current is true. phone is the official city hall number; source_url is the individual's TML profile.
    Officials only, official contact only: no email is published and none is inferred.
*/

select
    o.tml_city_id,
    o.tml_individual_id,
    o.title,
    o.name                                         as full_name,
    c.name                                         as jurisdiction_name,
    c.county,
    c.website_url,
    nullif(trim(o.phone), '')                      as phone,
    nullif(trim(o.address), '')                    as address,
    o.source_url,
    'TX'                                           as state_code,
    {{ state_code_to_name("'TX'") }}               as state,
    'government'                                   as office,
    true                                           as is_current,
    o.fetched_at
from {{ source('bronze', 'bronze_tml_official') }} o
join {{ source('bronze', 'bronze_tml_city') }} c on c.tml_city_id = o.tml_city_id
where nullif(trim(o.name), '') is not null
