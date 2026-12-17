{{ config(materialized='table', tags=['marts', 'meetings', 'meeting_sources', 'serving']) }}

/*
    The dated history of each government's meeting sources (#1824). Grain: one row per
    (jurisdiction_id, platform, url). Current and closed rows both appear: a portal that moved
    keeps its row with ended_at and end_reason, and its replacement is a new row. Nothing is deleted.
*/

select
    h.meeting_source_id,
    h.jurisdiction_id,
    j.state_code,
    j.state_name as state,
    h.platform,
    h.url,
    h.found_on,
    h.first_seen_at,
    h.last_ok_at,
    h.last_checked_at,
    h.last_status,
    h.ended_at,
    h.end_reason,
    h.is_current
from {{ ref('stg_jurisdiction_meeting_source_history') }} h
join {{ ref('jurisdictions') }} j on j.jurisdiction_id = h.jurisdiction_id
