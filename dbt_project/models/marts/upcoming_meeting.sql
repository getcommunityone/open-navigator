{{
  config(
    materialized='table',
    tags=['marts', 'meetings', 'upcoming', 'serving'],
    indexes=[
      {'columns': ['jurisdiction_id', 'meeting_date'], 'type': 'btree'},
      {'columns': ['meeting_date'], 'type': 'btree'}
    ]
  )
}}

/*
Mart: upcoming_meeting (#4571) — every posted future government meeting we hold, once, whatever its topic.

topic_upcoming keeps a meeting only when it can tie it to a curated topic, so most posted meetings never reached a
place's "Coming up" list (2026-12-18: 8,840 platform meetings in the next 60 days at 1,298 places; 473 listed at 76).
This mart lists them all. Grain: one row per (place, date, body).

PK  upcoming_meeting_id = md5(source_key).
FK  jurisdiction_id -> jurisdictions; platform_meeting_id -> platform_meeting;
    event_meeting_document_id -> event_meeting_document.

Four sources, in order of preference when two describe the same meeting:
  platform    a meeting platform's calendar (platform_meeting: CivicClerk, CivicPlus, Legistar, Granicus, IQM2 ...).
  agenda      a future agenda with no platform meeting (event_meeting_document: SuiteOne, own-site agendas ...).
  calendar    the government's own CivicPlus calendar (#5780: int_city_calendar_meeting), for a place that meets in person
              and posts the time, room and address there. When a source above already has the meeting (same place, date
              and body name), only its time and place are taken, where that source gives none. On a day such a source has
              a file with no board named, a calendar meeting it doesn't match is left out: they may be one meeting.
  livestream  a government's scheduled YouTube livestream, filtered as topic_upcoming filters it. A livestream on a
              day the place already has a posted meeting is taken to be that meeting and left out.

The same place, date and body name (lowercased, without a trailing date or "meeting") counts once; the kept row takes
the agenda link from any row of the group. A CivicPlus row is one file, keyed by the file's own id and never by its
board's name (platform_meeting_file_key, #5716). Only dates from the build day to a year ahead are kept: a calendar row dated
2126 is a typo, not a plan. The API shows meeting_date >= today, so a row that passed between builds is never shown.
Rule and coverage: web_docs/docs/development/upcoming-meetings.md.
*/

with

place as (
    select jurisdiction_id, coalesce(nullif(display_name, ''), name) as jurisdiction_name, state_code, state_name
    from {{ ref('jurisdictions') }}
),

platform_rows as (
    select
        'platform:' || p.platform_meeting_id                                        as source_key,
        'platform'                                                                  as source,
        1                                                                           as preference,
        p.jurisdiction_id,
        p.state_code,
        p.state,
        p.meeting_date,
        nullif(trim(p.meeting_time), '')                                            as meeting_time,
        nullif(trim(p.body_name), '')                                               as body_name,
        nullif(trim(p.title), '')                                                   as title,
        nullif(trim(p.location), '')                                                as location,
        p.agenda_url,
        coalesce(p.agenda_url, p.detail_url, 'https://' || p.portal)               as source_url,
        case when p.agenda_url is not null then 'Agenda' else 'Meeting page' end    as source_label,
        p.platform,
        p.platform_meeting_id,
        null::text                                                                  as event_meeting_document_id,
        null::text                                                                  as video_id,
        p.fetched_at::timestamptz                                                   as source_updated_at,
        case when p.platform = 'civicplus_agenda_center'
            then {{ platform_meeting_file_key('p.agenda_url', 'p.minutes_url', 'p.platform_meeting_id') }}
        end                                                                         as file_key
    from {{ ref('platform_meeting') }} as p
    left join {{ ref('stg_bronze_platform_meeting') }} as s
        on s.platform_meeting_id = p.platform_meeting_id
    where p.jurisdiction_id is not null
      and p.meeting_date between current_date and current_date + 365
      and coalesce(p.agenda_url, p.detail_url, p.portal) is not null
      and not coalesce(s.is_canceled, false)
      and coalesce(p.title, '') !~* '{{ canceled_meeting_title_regex() }}'
),

agenda_rows as (
    select
        'agenda:' || d.event_meeting_document_id                                    as source_key,
        'agenda'                                                                    as source,
        2                                                                           as preference,
        d.jurisdiction_id,
        d.state_code,
        d.state,
        d.doc_date                                                                  as meeting_date,
        null::text                                                                  as meeting_time,
        nullif(trim(d.body_name), '')                                               as body_name,
        nullif(trim(d.meeting_title), '')                                           as title,
        null::text                                                                  as location,
        d.document_url                                                              as agenda_url,
        d.document_url                                                              as source_url,
        'Agenda'                                                                    as source_label,
        d.source                                                                    as platform,
        null::text                                                                  as platform_meeting_id,
        d.event_meeting_document_id,
        null::text                                                                  as video_id,
        d.created_at::timestamptz                                                   as source_updated_at,
        null::text                                                                  as file_key
    from {{ ref('event_meeting_document') }} as d
    where d.document_type = 'agenda'
      and d.document_url is not null
      and d.jurisdiction_id is not null
      and d.doc_date between current_date and current_date + 365
      and coalesce(d.meeting_title, '') !~* '{{ canceled_meeting_title_regex() }}'
),

youtube_video as (
    select distinct on (y.video_id)
        y.video_id,
        nullif(trim(y.jurisdiction_id), '')                                         as jurisdiction_id,
        nullif(trim(y.state_code), '')                                              as state_code,
        nullif(trim(y.state), '')                                                   as state,
        y.title,
        y.event_date,
        y.video_url,
        y.duration_minutes,
        coalesce(y.last_updated, y.loaded_at)                                       as updated_at
    from {{ source('bronze', 'bronze_event_youtube') }} as y
    where y.video_id is not null
    order by y.video_id, coalesce(y.last_updated, y.loaded_at) desc nulls last
),

livestream_rows as (
    select
        'youtube:' || v.video_id                                                    as source_key,
        'livestream'                                                                as source,
        4                                                                           as preference,
        v.jurisdiction_id,
        v.state_code,
        v.state,
        v.event_date                                                                as meeting_date,
        -- A livestream's stored time is when the video was scheduled or published, not when the meeting starts.
        null::text                                                                  as meeting_time,
        null::text                                                                  as body_name,
        v.title,
        null::text                                                                  as location,
        null::text                                                                  as agenda_url,
        coalesce(v.video_url, 'https://www.youtube.com/watch?v=' || v.video_id)     as source_url,
        'Livestream'                                                                as source_label,
        'youtube'                                                                   as platform,
        null::text                                                                  as platform_meeting_id,
        null::text                                                                  as event_meeting_document_id,
        v.video_id,
        v.updated_at::timestamptz                                                   as source_updated_at,
        null::text                                                                  as file_key
    from youtube_video as v
    -- The same filter topic_upcoming uses: a livestream not yet held has no length; a government meeting, not a
    -- ceremony, webinar or celebration the same channel streams.
    where coalesce(v.duration_minutes, 0) = 0
      and v.event_date between current_date and current_date + 365
      and v.jurisdiction_id is not null
      and v.title ~* '(meeting|session|council|commission|board|hearing|committee|assembly|supervisors|\mboc\M)'
      and v.title !~* '(ceremony|webinar|reflection|celebration|parade|holiday|tree lighting|awards?|graduation)'
      and v.title !~* '{{ canceled_meeting_title_regex() }}'
),

posted as (
    select * from platform_rows
    union all
    -- An agenda a platform meeting already links is that meeting, whatever each calls the body.
    select a.*
    from agenda_rows as a
    where not exists (
        select 1 from platform_rows as p
        where p.jurisdiction_id = a.jurisdiction_id and p.agenda_url = a.agenda_url
    )
),

calendar_meeting as (
    select
        m.*,
        {{ upcoming_meeting_body_key('m.body_name') }}                              as body_key
    from {{ ref('int_city_calendar_meeting') }} as m
    where m.meeting_date between current_date and current_date + 365
      and m.body_name !~* '{{ canceled_meeting_title_regex() }}'
),

-- The time and place the calendar prints, per place, day and body. Two sessions of one body on a day give neither.
calendar_detail as (
    select
        jurisdiction_id,
        meeting_date,
        body_key,
        min(meeting_time)                                                           as meeting_time,
        min(location)                                                               as location
    from calendar_meeting
    where body_key is not null
    group by 1, 2, 3
    having count(*) = 1
),

calendar_rows as (
    select
        'calendar:' || m.city_calendar_meeting_id                                   as source_key,
        'calendar'                                                                  as source,
        3                                                                           as preference,
        m.jurisdiction_id,
        pl.state_code,
        pl.state_name                                                               as state,
        m.meeting_date,
        m.meeting_time,
        m.body_name,
        m.body_name                                                                 as title,
        m.location,
        null::text                                                                  as agenda_url,
        m.source_url,
        'Calendar'                                                                  as source_label,
        'civicplus_calendar'                                                        as platform,
        null::text                                                                  as platform_meeting_id,
        null::text                                                                  as event_meeting_document_id,
        null::text                                                                  as video_id,
        m.fetched_at::timestamptz                                                   as source_updated_at,
        null::text                                                                  as file_key
    from calendar_meeting as m
    join place as pl on pl.jurisdiction_id = m.jurisdiction_id
    where not exists (
        select 1 from posted as p
        where p.jurisdiction_id = m.jurisdiction_id
          and p.meeting_date = m.meeting_date
          and (coalesce(p.body_name, p.title) is null
               or {{ upcoming_meeting_body_key('coalesce(p.body_name, p.title)') }} = m.body_key)
    )
),

listed as (
    select * from posted
    union all
    select * from calendar_rows
),

candidates as (
    select * from listed
    union all
    select l.*
    from livestream_rows as l
    where not exists (
        select 1 from listed as p
        where p.jurisdiction_id = l.jurisdiction_id and p.meeting_date = l.meeting_date
    )
),

keyed as (
    select
        c.*,
        -- "Board of Appeals Hearing - 12/17/2026" and "Board of Appeals Hearing Meeting" are one body. A row with no
        -- body or title keeps its own key: two untitled meetings the same day are not taken to be one.
        coalesce(c.file_key, {{ upcoming_meeting_body_key("coalesce(c.body_name, c.title, '')") }}, c.source_key) as same_key
    from candidates as c
    inner join place as pl
        on pl.jurisdiction_id = c.jurisdiction_id
),

ranked as (
    select
        k.*,
        row_number() over (
            partition by k.jurisdiction_id, k.meeting_date, k.same_key
            order by k.preference, (k.agenda_url is null), (k.meeting_time is null), (k.body_name is null), k.source_key
        )                                                                           as rn,
        first_value(k.agenda_url) over (
            partition by k.jurisdiction_id, k.meeting_date, k.same_key
            order by (k.agenda_url is null), k.preference, k.source_key
        )                                                                           as group_agenda_url
    from keyed as k
)

select
    md5(r.source_key)                                                               as upcoming_meeting_id,
    r.source_key,
    r.source,
    r.jurisdiction_id,
    pl.jurisdiction_name,
    coalesce(r.state_code, pl.state_code)                                           as state_code,
    coalesce(r.state, pl.state_name)                                                as state,
    r.meeting_date,
    coalesce(r.meeting_time, cd.meeting_time)                                       as meeting_time,
    r.body_name,
    coalesce(r.title, r.body_name)                                                  as title,
    coalesce(r.location, cd.location)                                               as location,
    r.group_agenda_url                                                              as agenda_url,
    r.source_url,
    r.source_label,
    r.platform,
    r.platform_meeting_id,
    r.event_meeting_document_id,
    r.video_id,
    r.source_updated_at,
    now()                                                                           as built_at
from ranked as r
inner join place as pl
    on pl.jurisdiction_id = r.jurisdiction_id
left join calendar_detail as cd
    on cd.jurisdiction_id = r.jurisdiction_id
   and cd.meeting_date = r.meeting_date
   and cd.body_key = {{ upcoming_meeting_body_key("coalesce(r.body_name, r.title, '')") }}
where r.rn = 1
