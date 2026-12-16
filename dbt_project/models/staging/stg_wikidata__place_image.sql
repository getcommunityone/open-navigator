{{ config(materialized='view', tags=['staging', 'wikidata', 'place_photo']) }}

/*
    stg_wikidata__place_image (#2327): bronze_wikidata_place_image, one row per Wikidata item, cleaned for the
    place_photo mart.

    geoid: the Census code the place joins on. ingestion.wikidata.download stores a county's FIPS 6-4 code (P882,
    5 digits) and a city's FIPS 55-3 code (P774, state + place, 7 digits) in fips_code, hyphens removed. Anything
    else (a school district, a code of the wrong length) gets a null geoid and never joins.

    is_free_license: public domain, CC0, CC BY or CC BY-SA, as Commons names them (the same rule as
    api/routes/place_photo.py is_free_license). NC, ND and unclear licences are false.

    is_map_or_flag: the file is a drawing, a document, a locator map, a flag or a seal, by its file type or name
    ("OKMap-doton-HootOwl.PNG", "... Highlighted.svg"), so it makes no header photo.
*/

select
    nullif(btrim(wikidata_id), '')                                          as wikidata_id,
    upper(nullif(btrim(state_code), ''))::varchar(2)                        as state_code,
    jurisdiction_type                                                       as place_kind,
    case
        when jurisdiction_type = 'county'
             and regexp_replace(coalesce(fips_code, ''), '\D', '', 'g') ~ '^\d{5}$'
            then regexp_replace(fips_code, '\D', '', 'g')
        when jurisdiction_type = 'city'
             and regexp_replace(coalesce(fips_code, ''), '\D', '', 'g') ~ '^\d{7}$'
            then regexp_replace(fips_code, '\D', '', 'g')
    end::varchar(7)                                                         as geoid,
    source_property,
    file_name,
    nullif(btrim(image_url), '')                                            as image_url,
    nullif(btrim(commons_page_url), '')                                     as commons_page_url,
    nullif(btrim(credit_author), '')                                        as credit_author,
    nullif(btrim(license), '')                                              as license,
    nullif(btrim(license_url), '')                                          as license_url,
    width,
    height,
    fetched_at,
    coalesce(
        btrim(license) ~* '^(public domain|pd(-[a-z0-9.-]+)?|cc0( 1\.0)?|cc[ -]by( [0-9.]+)?([ -][a-z]{2})?|cc[ -]by-sa( [0-9.]+)?([ -][a-z]{2})?)$',
        false
    )                                                                       as is_free_license,
    coalesce(
        file_name ~* '\.(svg|pdf)$'
        or file_name ~ '[A-Z]{2}Map-'
        or file_name ~* '(^|[^a-z])(map|flag|seal|logo|locator|location|highlighted|highlighting|coat of arms)([^a-z]|$)',
        false
    )                                                                       as is_map_or_flag
from {{ source('bronze', 'bronze_wikidata_place_image') }}
where nullif(btrim(wikidata_id), '') is not null
