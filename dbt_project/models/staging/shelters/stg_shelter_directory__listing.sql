/*
    Staging: HomelessShelterDirectory.org listings (#2285).
    Source: https://www.homelessshelterdirectory.org/ via ingestion.shelters.directory.
    Grain: one row per approved listing still in place (listing_id).

    The site's service flags ('1'/'0' strings) become booleans. description_text is the
    listing's description with the HTML tags and any email addresses taken out (a description
    may name a staff member's email; we keep the organization's phone and website only).
    An update date that isn't a real date is null. contact_name, email and fax are the shelter's
    own contact (staff in their role); they stay in staging and the gold mart doesn't serve them. Coordinates outside the U.S. range or
    at 0,0 are null, never guessed. Listings the site hasn't approved, or that redirect to
    another listing, are left out.
*/

with src as (
    select listing_id, source_url, record as r, first_seen_at, last_seen_at
    from {{ source('bronze', 'bronze_shelter_directory_listing') }}
),

typed as (
    select
        listing_id,
        nullif(btrim(r ->> 'title'), '')                                    as name,
        nullif(btrim(r ->> 'type'), '')                                     as listing_type,
        nullif(btrim(r ->> 'description'), '')                              as description_html,
        nullif(btrim(concat_ws(' ', nullif(btrim(r ->> 'address'), ''), nullif(btrim(r ->> 'address_2'), ''))), '') as address,
        nullif(btrim(r ->> 'city'), '')                                     as city,
        nullif(btrim(r ->> 'county'), '')                                   as county_name,
        case when upper(btrim(r ->> 'state')) ~ '^[A-Z]{2}$' then upper(btrim(r ->> 'state')) end as state_code,
        case when btrim(r ->> 'zip') ~ '^[0-9]{5}' then left(btrim(r ->> 'zip'), 5) end as zip,
        nullif(btrim(r ->> 'phone'), '')                                    as phone,
        nullif(btrim(r ->> 'contact'), '')                                  as contact_name,
        case when btrim(r ->> 'email') ~ '^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$' then lower(btrim(r ->> 'email')) end as email,
        nullif(btrim(r ->> 'fax'), '')                                      as fax,
        case when btrim(r ->> 'website') ~* '^https?://' then btrim(r ->> 'website') end as website_url,
        case when btrim(r ->> 'latitude') ~ '^-?[0-9]+(\.[0-9]+)?$' then (r ->> 'latitude')::double precision end  as lat_raw,
        case when btrim(r ->> 'longitude') ~ '^-?[0-9]+(\.[0-9]+)?$' then (r ->> 'longitude')::double precision end as lon_raw,
        case when (r ->> 'last_update') ~ '^(19|20)[0-9]{2}-' and pg_input_is_valid(r ->> 'last_update', 'timestamp') then (r ->> 'last_update')::timestamp end as source_updated_at,
        coalesce(r ->> 'mens', '0') = '1'            as flag_men,
        coalesce(r ->> 'womens', '0') = '1'          as flag_women,
        coalesce(r ->> 'family', '0') = '1'          as flag_family,
        coalesce(r ->> 'seniors', '0') = '1'         as flag_seniors,
        coalesce(r ->> 'teens', '0') = '1'           as flag_youth,
        coalesce(r ->> 'childrens', '0') = '1'       as flag_children,
        coalesce(r ->> 'veteran', '0') = '1'         as flag_veterans,
        coalesce(r ->> 'domestic', '0') = '1'        as flag_domestic_violence,
        coalesce(r ->> 'transitional', '0') = '1'    as flag_transitional,
        coalesce(r ->> 'housing', '0') = '1'         as flag_housing,
        coalesce(r ->> 'emergency', '0') = '1'       as flag_emergency,
        coalesce(r ->> 'dayshelter', '0') = '1'      as flag_day_shelter,
        coalesce(r ->> 'foodbank', '0') = '1'        as flag_food_bank,
        coalesce(r ->> 'soupkitchen', '0') = '1'     as flag_soup_kitchen,
        coalesce(r ->> 'baglunch', '0') = '1'        as flag_bag_lunch,
        coalesce(r ->> 'medical', '0') = '1'         as flag_medical,
        coalesce(r ->> 'mentalhealth', '0') = '1'    as flag_mental_health,
        coalesce(r ->> 'alcohol', '0') = '1' or coalesce(r ->> 'drug', '0') = '1' as flag_substance_use,
        coalesce(r ->> 'legalaid', '0') = '1'        as flag_legal_aid,
        source_url,
        first_seen_at,
        last_seen_at,
        coalesce(r ->> 'approved', '0') = '1'                               as is_approved,
        nullif(btrim(coalesce(r ->> 'redirect', '')), '') is not null       as is_redirect
    from src
)

select
    listing_id,
    name,
    listing_type,
    btrim(regexp_replace(regexp_replace(
        replace(replace(replace(replace(replace(replace(
            regexp_replace(description_html, '<[^>]+>', ' ', 'g'),
            '&nbsp;', ' '), '&amp;', '&'), '&#39;', ''''), '&#039;', ''''), '&rsquo;', ''''), '&quot;', '"'),
        '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '', 'g'),
        '\s+', ' ', 'g'))                                                   as description_text,
    address,
    city,
    county_name,
    state_code,
    zip,
    phone,
    contact_name,
    email,
    fax,
    website_url,
    case when lat_raw between 17 and 72 and lon_raw between -180 and -64 then lat_raw end as latitude,
    case when lat_raw between 17 and 72 and lon_raw between -180 and -64 then lon_raw end as longitude,
    source_updated_at,
    flag_men, flag_women, flag_family, flag_seniors, flag_youth, flag_children, flag_veterans,
    flag_domestic_violence, flag_transitional, flag_housing, flag_emergency, flag_day_shelter,
    flag_food_bank, flag_soup_kitchen, flag_bag_lunch, flag_medical, flag_mental_health,
    flag_substance_use, flag_legal_aid,
    source_url,
    first_seen_at,
    last_seen_at
from typed
where is_approved and not is_redirect and name is not null
