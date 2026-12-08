/*
    gold.meeting_date_review — our meetings whose stored date disagrees with the date said at their opening (#2271).

    GRAIN: one row per event_meeting_id whose transcript states a date (int_event_meeting__spoken_date) that is not
    event_meeting.meeting_date. A worklist for a person, not served and not applied: a caption can mishear a date
    ("April 21st 2012 for 2020"), and the opening can name another meeting, so nothing here changes event_meeting.

    spoken_weekday_confirms is the strongest sign the said date is right: the weekday said with it ("Monday,
    November 2nd") is that date's weekday. likely_cause: days_off (1-3 days apart), year_off (360-370 days), other.

    PK : event_meeting_id
    FK : event_meeting_id -> event_meeting
*/

with

ours as (
    select
        event_meeting_id,
        video_id,
        case when meeting_date ~ '^\d{4}-\d{2}-\d{2}' then left(meeting_date, 10)::date end as meeting_date
    from {{ ref('event_meeting') }}
    where video_id is not null
),

spoken as (
    select video_id, spoken_meeting_date, spoken_weekday
    from {{ ref('int_event_meeting__spoken_date') }}
    where spoken_meeting_date is not null
)

select
    o.event_meeting_id::integer                                             as event_meeting_id,
    o.video_id::text                                                        as video_id,
    o.meeting_date::date                                                    as meeting_date,
    s.spoken_meeting_date::date                                             as spoken_meeting_date,
    (s.spoken_meeting_date - o.meeting_date)::integer                       as days_apart,
    coalesce(s.spoken_weekday = lower(trim(to_char(s.spoken_meeting_date, 'FMDay'))), false)::boolean
                                                                            as spoken_weekday_confirms,
    (case
        when abs(s.spoken_meeting_date - o.meeting_date) between 1 and 3 then 'days_off'
        when abs(s.spoken_meeting_date - o.meeting_date) between 360 and 370 then 'year_off'
        else 'other'
    end)::text                                                              as likely_cause
from ours o
join spoken s on s.video_id = o.video_id
where o.meeting_date is not null
  and s.spoken_meeting_date <> o.meeting_date
