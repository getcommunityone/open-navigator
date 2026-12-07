/*
    Staging: women's shelters listed on WomenShelters.org (#2288).
    Source: bronze.bronze_womenshelters_listing, landed by ingestion.shelters.womenshelters.
    Grain: one row per listing_id.

    The site shows street addresses only as images. We don't read them, so street is always
    null, and the pages carry no coordinates. Rows are placed by city name in homeless_resource.
    Most listings are domestic violence programs. The listing's own email and fax stay in
    bronze and staging and aren't served.
*/

with src as (
    select listing_id, record as r, page_url, last_seen_at
    from {{ source('bronze', 'bronze_womenshelters_listing') }}
)

select
    listing_id::int                                                           as listing_id,
    nullif(btrim(r ->> 'name'), '')                                           as name,
    nullif(btrim(r ->> 'city'), '')                                           as city,
    case when upper(btrim(r ->> 'state')) ~ '^[A-Z]{2}$' then upper(btrim(r ->> 'state')) end as state_code,
    case when btrim(r ->> 'zip') ~ '^[0-9]{5}' then left(btrim(r ->> 'zip'), 5) end as zip,
    nullif(btrim(r ->> 'phone'), '')                                          as phone,
    case when btrim(r ->> 'website') ~* '^https?://' then btrim(r ->> 'website') end as website_url,
    case when lower(btrim(r ->> 'email')) ~ '^[^@\s]+@[^@\s]+\.[a-z]{2,}$' then lower(btrim(r ->> 'email')) end as email,
    nullif(btrim(r ->> 'fax'), '')                                            as fax,
    nullif(btrim(concat_ws(' ', r ->> 'description', r ->> 'services_text')), '') as description,
    page_url                                                                  as source_url,
    last_seen_at
from src
