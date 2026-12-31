{{ config(materialized='view') }}

/*
    Staging: council, commission and board members as each government's own website lists them (#3052).

    Source: bronze.bronze_official_page_person (scrapers.officials.read_pages), rows of the roster rule only. The other
    rules also read staff directories, whose rows stay in bronze.

    GRAIN: one row per (jurisdiction_id, member). Bronze keeps everyone a page ever listed, so only the newest read of
    each government counts: a member who has left the page is not carried.
*/

with roster as (
    select
        *,
        max(fetched_at) over (partition by jurisdiction_id) as last_read_at
    from {{ source('bronze', 'bronze_official_page_person') }}
    where extractor = 'cms:governing_body_roster'
      and nullif(btrim(full_name), '') is not null
      and nullif(btrim(title), '') is not null
)

select
    'official_page:' || md5(jurisdiction_id || '|' || lower(btrim(full_name))) as official_page_id,
    jurisdiction_id,
    btrim(full_name)                                as full_name,
    btrim(title)                                    as title,
    nullif(btrim(office), '')                       as body_name,
    nullif(btrim(email), '')                        as email,
    source_url,
    fetched_at
from roster
where fetched_at = last_read_at
