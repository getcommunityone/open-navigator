{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'meetings', 'meeting_date']
    )
}}

/*
    gold.meeting_date_backfill — weekday-confirmed meeting dates recovered from opening transcripts for
    event_meeting rows whose stored meeting_date is null or implausible.

    Why a separate model instead of mutating event_meeting: event_meeting is append-only (stable ids,
    ~30 child FKs). Serving queries and views can coalesce(m.meeting_date, bf.backfilled_meeting_date)
    while keeping full provenance on where the date came from.

    Only rows where the spoken weekday ("Monday, November 2nd") matches the calendar weekday of
    spoken_meeting_date are kept, matching the strongest validation signal in meeting_date_review.

    GRAIN: one row per event_meeting_id.
    PK   : event_meeting_id.
    FK   : event_meeting_id -> event_meeting.
*/

with missing_dates as (
    select
        m.event_meeting_id,
        m.video_id
    from {{ ref('event_meeting') }} as m
    where m.video_id is not null
      and nullif(trim({{ coerce_plausible_meeting_date('m.meeting_date', 'm.meeting_id') }}), '') is null
),

spoken as (
    select
        s.video_id,
        s.spoken_meeting_date,
        s.spoken_weekday
    from {{ ref('int_event_meeting__spoken_date') }} as s
    where s.spoken_meeting_date is not null
      and nullif(trim(s.spoken_weekday), '') is not null
      and s.spoken_weekday = lower(trim(to_char(s.spoken_meeting_date, 'FMDay')))
      and s.spoken_meeting_date between date '2000-01-01' and current_date
)

select
    md.event_meeting_id::integer      as event_meeting_id,
    md.video_id::text                 as video_id,
    sp.spoken_meeting_date::date      as backfilled_meeting_date,
    sp.spoken_weekday::text           as spoken_weekday,
    'spoken_transcript'::text         as date_source
from missing_dates as md
inner join spoken as sp
    on sp.video_id = md.video_id
