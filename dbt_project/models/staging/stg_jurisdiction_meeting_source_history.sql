{{ config(materialized='view', tags=['staging', 'meetings', 'meeting_sources']) }}

/*
staging.stg_jurisdiction_meeting_source_history — the dated history of where each government
publishes its meetings (#1824). Grain: one row per (jurisdiction_id, platform, url), the bronze PK.

Light typing only: trimmed text, and meeting_source_id = md5(jurisdiction_id | platform | url),
the same key the bronze table generates. A source that moved has ended_at and end_reason; it is
never deleted. is_current = ended_at is null.

SOURCE: bronze.bronze_jurisdiction_meeting_source_history
(scrapers.discovery.survey_meeting_sources and scrapers.platforms.run write it).
*/

select
    md5(jurisdiction_id || '|' || platform || '|' || url)   as meeting_source_id,
    btrim(jurisdiction_id)::text                            as jurisdiction_id,
    btrim(platform)::text                                   as platform,
    btrim(url)::text                                        as url,
    nullif(btrim(found_on), '')::text                       as found_on,
    first_seen_at::timestamptz                              as first_seen_at,
    last_ok_at::timestamptz                                 as last_ok_at,
    last_checked_at::timestamptz                            as last_checked_at,
    nullif(btrim(last_status), '')::text                    as last_status,
    ended_at::timestamptz                                   as ended_at,
    nullif(btrim(end_reason), '')::text                     as end_reason,
    (ended_at is null)                                      as is_current
from {{ source('bronze', 'bronze_jurisdiction_meeting_source_history') }}
