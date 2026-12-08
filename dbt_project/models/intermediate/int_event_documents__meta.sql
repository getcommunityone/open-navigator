{{ config(materialized='table', indexes=[{'columns': ['video_id'], 'unique': true}]) }}

/*
int_event_documents__meta (#1496): int_event_documents__source without the text, built once per run.

event_documents' incremental filter and its sync post-hook (removals, metadata, event_id) read this small table
instead of evaluating the source view again. One row per video_id.
*/

select
    video_id,
    event_id,
    transcript_source,
    created_at,
    event_title,
    event_date,
    jurisdiction_name,
    jurisdiction_type,
    state_code,
    state,
    city,
    video_url
from {{ ref('int_event_documents__source') }}
