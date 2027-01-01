{{ config(materialized='view') }}

/*
    Staging: who each council page listed, and on what day (#6065).

    Source: bronze.bronze_official_roster_sighting (scrapers.officials.read_pages for today's pages,
    scrapers.officials.archive_history for archive.org's dated copies). Nothing in it is ever changed.

    GRAIN: one row per (jurisdiction_id, seen_on, member_key). A day read from both sources keeps the government's own page.
    member_key is the first and last name, so "Ann B. Lee" and "Ann Lee, Jr." are one member.
*/

select distinct on (jurisdiction_id, seen_on, member_key)
    jurisdiction_id,
    seen_on,
    member_key,
    full_name,
    title,
    source_kind,
    source_url,
    fetched_at
from (
    select
        jurisdiction_id,
        seen_on,
        coalesce({{ person_name_key('full_name') }}, lower(btrim(full_name))) as member_key,
        btrim(full_name) as full_name,
        nullif(btrim(title), '') as title,
        source_kind,
        source_url,
        fetched_at
    from {{ source('bronze', 'bronze_official_roster_sighting') }}
    where nullif(btrim(full_name), '') is not null
) as s
order by jurisdiction_id, seen_on, member_key, (source_kind = 'website') desc, length(title) desc nulls last, full_name
