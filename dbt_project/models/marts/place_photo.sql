{{ config(materialized='table', tags=['marts', 'place_photo']) }}

/*
    place_photo (#2327): the header photo for a place page, one row per jurisdiction (PK place_photo_id, FK
    jurisdiction_id -> jurisdictions). Served in public (publish_public_serving) and read by
    GET /api/jurisdiction/{jurisdiction_id}/photo (api/routes/place_photo.py).

    - Places only: a county joins on its 5-digit geoid, a city on its 7-digit Census place geoid
      (stg_wikidata__place_image). School districts and states get no photo here.
    - Only freely licensed files with a named author and https links: public domain, CC0, CC BY, CC BY-SA. A file
      without a clear licence is left out; the API checks again.
    - No locator maps, flags, seals or documents (is_map_or_flag, from the file's type and name).
    - When several Wikidata items match one place, the banner (P948) wins over the main image (P18), then the wider
      file, then the lowest Wikidata id, so the choice is stable.
    - A place with no row gets a plain header background. Nothing is filled in or invented.
*/

with img as (
    select *
    from {{ ref('stg_wikidata__place_image') }}
    where geoid is not null
      and is_free_license
      and not is_map_or_flag
      and credit_author is not null
      and image_url like 'https://%'
      and commons_page_url like 'https://%'
),

place as (
    select jurisdiction_id, geoid, jurisdiction_category
    from {{ ref('jurisdictions') }}
    where jurisdiction_category in ('county', 'municipality')
),

matched as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id,
        i.wikidata_id,
        i.source_property,
        i.file_name,
        i.image_url,
        i.commons_page_url,
        i.credit_author,
        i.license,
        case when i.license_url ~* '^https?://' then i.license_url end as license_url,
        i.width,
        i.height,
        i.fetched_at
    from img i
    join place p
        on p.geoid = i.geoid
       and p.jurisdiction_category = case i.place_kind when 'county' then 'county' when 'city' then 'municipality' end
    order by
        p.jurisdiction_id,
        (i.source_property = 'P948') desc,
        i.width desc nulls last,
        i.wikidata_id
)

select
    ('place_photo:' || jurisdiction_id)::text   as place_photo_id,
    jurisdiction_id::text                       as jurisdiction_id,
    image_url::text                             as image_url,
    credit_author::text                         as credit_author,
    license::text                               as license,
    license_url::text                           as license_url,
    commons_page_url::text                      as commons_page_url,
    source_property::text                       as source_property,
    wikidata_id::text                           as wikidata_id,
    file_name::text                             as file_name,
    width::integer                              as width,
    height::integer                             as height,
    fetched_at::timestamptz                     as fetched_at
from matched
