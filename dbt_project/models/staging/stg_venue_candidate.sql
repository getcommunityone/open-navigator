{{ config(materialized='view') }}

/*
    Staging: venue candidates (#3380 part 2), typed from bronze.bronze_venue_candidate. One row per
    (source, jurisdiction_id, candidate_key). A source's newest run per state is the truth: a candidate the last run
    no longer found (bronze only upserts) is left out.
*/

select
    source::text                              as source,
    jurisdiction_id::text                     as jurisdiction_id,
    candidate_key::text                       as candidate_key,
    btrim(name)::text                         as venue_name,
    name_variants::text[]                     as name_variants,
    venue_kind::text                          as venue_kind,
    upper(state_code)::text                   as state_code,
    coalesce(meeting_count, 0)::integer       as meeting_count,
    nullif(btrim(address), '')::text          as address,
    nullif(btrim(page_url), '')::text         as page_url,
    nullif(btrim(calendar_url), '')::text     as calendar_url,
    nullif(btrim(calendar_feed_url), '')::text as calendar_feed_url,
    nullif(btrim(matched_venue_id), '')::text as matched_venue_id,
    fetched_at::timestamptz                   as fetched_at
from (
    select *, max(fetched_at) over (partition by source, state_code) as latest_run
    from {{ source('bronze', 'bronze_venue_candidate') }}
) c
where nullif(btrim(name), '') is not null and fetched_at = latest_run
