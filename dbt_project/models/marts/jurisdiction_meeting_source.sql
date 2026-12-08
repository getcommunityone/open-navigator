{{ config(materialized='table', tags=['marts', 'meetings', 'meeting_sources', 'serving']) }}

/*
    Where each government publishes its meetings now (#1824). Grain: one row per current
    source (ended_at is null). The closed ones stay in jurisdiction_meeting_source_history.
*/

select
    meeting_source_id,
    jurisdiction_id,
    state_code,
    state,
    platform,
    url,
    found_on,
    first_seen_at,
    last_ok_at,
    last_checked_at,
    last_status
from {{ ref('jurisdiction_meeting_source_history') }}
where ended_at is null
