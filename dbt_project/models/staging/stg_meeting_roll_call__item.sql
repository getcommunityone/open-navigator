{{ config(materialized='view', tags=['staging', 'meetings', 'roll_call']) }}

/*
staging.stg_meeting_roll_call__item (#5632): each action with a vote in a clerk's meeting record. Grain: one row per
(meeting_key, item_key), the bronze key. Each record keeps its newest reading only: a later reader_version replaces an
earlier one here, and the earlier rows stay in bronze.

SOURCE: bronze.bronze_meeting_roll_call_item (python -m ingestion.meetings.clerk_record, and
python -m ingestion.meetings.minutes_votes for minutes that write each vote out, #5826).
*/
select
    md5('clerk_record|' || meeting_key || '|' || item_key)  as roll_call_item_id,
    meeting_key::text                                       as meeting_key,
    item_key::text                                          as item_key,
    jurisdiction_id::text                                   as jurisdiction_id,
    body_name::text                                         as body_name,
    meeting_date::date                                      as meeting_date,
    item_title::text                                        as item_title,
    result::text                                            as recorded_result,
    yes_count::integer                                      as yes_count,
    no_count::integer                                       as no_count,
    names_known::boolean                                    as names_known,
    source_url::text                                        as source_url,
    fetched_at::timestamptz                                 as fetched_at
from (
    select *, max(reader_version) over (partition by meeting_key) as newest_reading
    from {{ source('bronze', 'bronze_meeting_roll_call_item') }}
) as r
where reader_version = newest_reading
