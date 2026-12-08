{{ config(materialized='table') }}

/*
    The date each Open Publica transcript states at its opening (#2271), read once so meeting_openpublica doesn't
    rescan 65k transcripts on every build.

    GRAIN: one row per Open Publica meeting_id whose downloaded transcript states a date in a meeting context
    (macros/spoken_meeting_date.sql). Meetings with no such date have no row.
*/

with

t as (
    select meeting_id::text as meeting_id, transcript_text
    from {{ source('bronze', 'bronze_openpublica_transcript') }}
    where status = 'ok' and transcript_text is not null
),

matched as (
    select t.meeting_id, t.transcript_text, {{ spoken_date_match('t.transcript_text') }} as r
    from t
)

select
    meeting_id,
    {{ spoken_date_from_match('r') }}                         as spoken_meeting_date,
    {{ spoken_weekday_for_match('transcript_text', 'r') }}    as spoken_weekday
from matched
where r is not null
