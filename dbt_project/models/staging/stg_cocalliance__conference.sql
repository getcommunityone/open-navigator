{{ config(materialized='view') }}

/*
    Staging: homelessness and housing conferences listed by CoC Alliance (#2181). Latest scrape batch only; one
    row per conference edition (name + start date). Only what the page states.

    Location is one string, "Venue, City, ST" (venue optional: "Washington, DC" has none), or a placeholder
    such as "City not posted yet". state_code is the trailing 2-letter code; city the part before it; venue the
    rest. A placeholder or a location with no trailing state code leaves city and state_code null.
*/

with latest as (
    select *
    from {{ source('bronze', 'bronze_conference_cocalliance') }}
    where scrape_batch_id = (
        select scrape_batch_id
        from {{ source('bronze', 'bronze_conference_cocalliance') }}
        order by scraped_at desc, id desc
        limit 1
    )
),

fields as (
    select
        nullif(trim(raw_event ->> 'name'), '')                          as conference_name,
        nullif(trim(raw_event -> 'organizer' ->> 'name'), '')           as organizer_name,
        nullif(raw_event ->> 'startDate', '')::date                     as start_date,
        coalesce(nullif(raw_event ->> 'endDate', '')::date,
                 nullif(raw_event ->> 'startDate', '')::date)           as end_date,
        nullif(trim(coalesce(raw_event -> 'location' ->> 'name',
                             raw_event -> 'location' ->> 'address')), '') as location_text,
        nullif(trim(raw_event ->> 'url'), '')                           as website_url,
        source_url,
        scraped_at
    from latest
),

parsed as (
    select
        *,
        string_to_array(location_text, ', ') as parts
    from fields
)

select
    conference_name,
    organizer_name,
    start_date,
    end_date,
    case when upper(parts[cardinality(parts)]) ~ '^[A-Z]{2}$' and cardinality(parts) >= 2
         then nullif(trim(parts[cardinality(parts) - 1]), '') end        as city,
    case when upper(parts[cardinality(parts)]) ~ '^[A-Z]{2}$' and cardinality(parts) >= 2
         then upper(parts[cardinality(parts)]) end                       as state_code,
    case when upper(parts[cardinality(parts)]) ~ '^[A-Z]{2}$' and cardinality(parts) >= 3
         then nullif(trim(array_to_string(parts[1:cardinality(parts) - 2], ', ')), '') end as venue_name,
    website_url,
    source_url,
    scraped_at
from parsed
where conference_name is not null
  and start_date is not null
