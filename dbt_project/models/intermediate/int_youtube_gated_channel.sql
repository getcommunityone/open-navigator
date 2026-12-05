{{
  config(
    materialized='view',
    tags=['intermediate', 'youtube', 'junk-gate']
  )
}}

/*
The junk-channel gate rule, written once (#1771).

One row per YouTube channel the ingestion-track classifier POSITIVELY flags:
is_junk = TRUE (entertainment / creator / webinar channel) or is_government = FALSE.
Unclassified channels (no verdict row, or both flags NULL) are NOT gated: a channel
is never dropped merely because it has not been scored yet.

Read by: int_youtube_gated_video (and so event_meeting and its readers),
int_event_youtube__jurisdiction_resolved, event_youtube_with_jurisdiction.

A VIEW on purpose: ~1k source rows, always current with the latest verdicts
(no rebuild step between a new verdict and the gate), and nothing to go stale.
*/

select distinct nullif(trim(channel_id), '') as channel_id
from {{ source('bronze', 'bronze_youtube_channel_classification') }}
where nullif(trim(channel_id), '') is not null
  and (is_junk is true or is_government is false)
