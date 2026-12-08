{{ config(materialized='view') }}

/*
    Staging: Texas city officials from the Texas Municipal League directory (https://directory.tml.org/), #2520.

    Sources (landed by ingestion.tml.directory):
      bronze.bronze_tml_city      (one row per city profile)
      bronze.bronze_tml_official  (one row per city x individual x title)

    GRAIN: one row per (tml_city_id, tml_individual_id, title). The directory lists current officeholders, so
    is_current is true. phone is the city hall number only (null when the member listed another); the member's listed
    address stays in bronze and is not carried here, since it can be a home address; source_url is the individual's TML profile.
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
    -- Served phone is the city hall number only (#2520 privacy): TML prints whatever each member listed, which can be a
    -- personal number, so an official's phone is kept only when its digits match the city profile's phone.
    case
        when regexp_replace(o.phone, '[^0-9]', '', 'g') <> ''
         and regexp_replace(o.phone, '[^0-9]', '', 'g') = regexp_replace(c.phone, '[^0-9]', '', 'g')
            then trim(o.phone)
    end                                            as phone,
    o.source_url,
    'TX'                                           as state_code,
    {{ state_code_to_name("'TX'") }}               as state,
    'government'                                   as office,
    true                                           as is_current,
    o.fetched_at
from {{ source('bronze', 'bronze_tml_official') }} o
join {{ source('bronze', 'bronze_tml_city') }} c on c.tml_city_id = o.tml_city_id
where nullif(trim(o.name), '') is not null
