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
              A posted agenda whose title names the calendar's board ("Planning Commission Meeting Materials 20270104")
              is that meeting: the row keeps the calendar's name, time and place and the file's agenda link (#5889).
              With two boards on a day each file goes to its own, and one file to a meeting: another stays its own row.
              A work session, a workshop, a special meeting or a committee is not the board's regular meeting, and a year's schedule is no agenda.
  livestream  a government's scheduled YouTube livestream, filtered as topic_upcoming filters it. A livestream on a
              day the place already has a posted meeting is taken to be that meeting and left out.

The same place, date and body name (lowercased, without a trailing date or "meeting") counts once; the kept row takes
the agenda link from any row of the group. A CivicPlus row is one file, keyed by the file's own id and never by its
board's name (platform_meeting_file_key, #5716). Only dates from the build day to a year ahead are kept: a calendar row dated
2126 is a typo, not a plan. The API shows meeting_date >= today, so a row that passed between builds is never shown.

What it will be about (#5889): agenda_items is the posted agenda's own items (bronze_meeting_agenda_item, picked by rules).
With no agenda posted, last_meeting_date and last_meeting_items are those of the same board's last meeting at the place,
no more than 120 days before ("regular" or "special" before its name makes no other board), and only on the board's next meeting: the ones after it have another meeting in between. If
the last meeting we hold has no items, nothing older stands in for it. A packet posted under several committees' own files
gives items to none of them: they are the first committee's (upcoming_meeting_shared_files).
Rule and coverage: web_docs/docs/development/upcoming-meetings.md.
*/

{% set other_session_regex = '\\m(work ?sessions?|workshops?|study sessions?|special|retreat|sub ?committee|committee|schedule)\\M' %}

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

-- What names a posted agenda: its title, else its body. "&" reads as "and".
agenda_file as materialized (
    select
        p.source_key,
        p.jurisdiction_id,
        p.meeting_date,
        {{ upcoming_meeting_body_key("replace(coalesce(p.title, p.body_name), '&', ' and ')") }} as title_key
    from posted as p
    where p.agenda_url is not null
      and coalesce(p.title, p.body_name) is not null
      and exists (
          select 1 from calendar_meeting as m
          where m.jurisdiction_id = p.jurisdiction_id and m.meeting_date = p.meeting_date
      )
),

calendar_board as materialized (
    select
        m.city_calendar_meeting_id,
        m.jurisdiction_id,
        m.meeting_date,
        m.body_name,
        m.meeting_time,
        m.location,
        {{ upcoming_meeting_body_key("replace(m.body_name, '&', ' and ')") }}        as board_key
    from calendar_meeting as m
),

-- One entry of the board that day: with two sessions we can't tell whose the file is.
calendar_board_once as (
    select b.*
    from calendar_board as b
    where b.board_key is not null
      and not exists (
          select 1 from calendar_board as o
          where o.jurisdiction_id = b.jurisdiction_id
            and o.meeting_date = b.meeting_date
            and o.board_key = b.board_key
            and o.city_calendar_meeting_id <> b.city_calendar_meeting_id
      )
),

-- A file goes to the longest board name its title holds as whole words.
file_board as (
    select distinct on (f.source_key)
        f.source_key,
        f.title_key,
        b.*
    from agenda_file as f
    join calendar_board_once as b
        on b.jurisdiction_id = f.jurisdiction_id
       and b.meeting_date = f.meeting_date
       and position(' ' || b.board_key || ' ' in ' ' || f.title_key || ' ') > 0
       and (f.title_key = b.board_key or position(' ' in b.board_key) > 0)
    where coalesce(substring(replace(f.title_key, b.board_key, ' ') from '{{ other_session_regex }}'), '') = ''
    order by f.source_key, length(b.board_key) desc, b.city_calendar_meeting_id
),

-- And a meeting takes one file: the one whose title says least besides the board.
calendar_file as (
    select distinct on (f.city_calendar_meeting_id) f.*
    from file_board as f
    order by f.city_calendar_meeting_id, length(f.title_key), f.source_key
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
      and m.city_calendar_meeting_id not in (select f.city_calendar_meeting_id from calendar_file as f)
),

-- A posted agenda that is a calendar meeting reads as the calendar has it.
posted_named as (
    select
        p.source_key,
        p.source,
        p.preference,
        p.jurisdiction_id,
        p.state_code,
        p.state,
        p.meeting_date,
        coalesce(f.meeting_time, p.meeting_time)                                    as meeting_time,
        coalesce(f.body_name, p.body_name)                                          as body_name,
        coalesce(f.body_name, p.title)                                              as title,
        coalesce(f.location, p.location)                                            as location,
        p.agenda_url,
        p.source_url,
        p.source_label,
        p.platform,
        p.platform_meeting_id,
        p.event_meeting_document_id,
        p.video_id,
        p.source_updated_at,
        p.file_key
    from posted as p
    left join calendar_file as f
        on f.source_key = p.source_key
),

listed as (
    select * from posted_named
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
            order by k.preference, (k.source_key not in (select f.source_key from calendar_file as f)), (k.agenda_url is null), (k.meeting_time is null), (k.body_name is null), k.source_key
        )                                                                           as rn,
        first_value(k.agenda_url) over (
            partition by k.jurisdiction_id, k.meeting_date, k.same_key
            order by (k.agenda_url is null), k.preference, k.source_key
        )                                                                           as group_agenda_url
    from keyed as k
),

coming_file as (
    select p.jurisdiction_id, p.meeting_date, p.title, p.body_name, p.agenda_url from posted as p
),

coming_file_named as materialized (
    {{ upcoming_meeting_named_files('coming_file') }}
),

posted_shared as (
    {{ upcoming_meeting_shared_files('coming_file') }}
),

meeting as (
    select
        r.*,
        case when s.agenda_url is null then nullif(i.items, '{}'::text[]) end       as agenda_items,
        {{ upcoming_meeting_plain_board(upcoming_meeting_body_key("coalesce(r.body_name, r.title)")) }} as board_key
    from ranked as r
    left join posted_shared as s
        on s.jurisdiction_id = r.jurisdiction_id
       and s.agenda_url = r.group_agenda_url
    left join {{ source('bronze', 'bronze_meeting_agenda_item') }} as i
        on i.jurisdiction_id = r.jurisdiction_id
       and i.url_sha256 = encode(sha256(convert_to(r.group_agenda_url, 'UTF8')), 'hex')
    where r.rn = 1
),

-- The board's next meeting, when its agenda isn't posted. The one after it has another meeting in between.
board_next as (
    select jurisdiction_id, board_key, min(meeting_date) as meeting_date
    from meeting
    where board_key is not null
    group by 1, 2
    having (array_agg(group_agenda_url order by meeting_date, group_agenda_url nulls last))[1] is null
),

-- Those places' meetings of the last 120 days, from the same calendars and files, under each name they carry. The plain
-- word is looked for first: the pattern is slow over 250,000 titles.
held as (
    select p.jurisdiction_id, p.meeting_date, p.body_name, p.title, p.agenda_url
    from {{ ref('platform_meeting') }} as p
    left join {{ ref('stg_bronze_platform_meeting') }} as s
        on s.platform_meeting_id = p.platform_meeting_id
    where p.jurisdiction_id in (select b.jurisdiction_id from board_next as b)
      and p.meeting_date between current_date - 120 and current_date - 1
      and not coalesce(s.is_canceled, false)
      and not (coalesce(p.title, '') ilike '%cancel%' and coalesce(p.title, '') ~* '{{ canceled_meeting_title_regex() }}')

    union all

    select d.jurisdiction_id, d.doc_date, d.body_name, d.meeting_title, d.document_url
    from {{ ref('event_meeting_document') }} as d
    where d.document_type = 'agenda'
      and d.jurisdiction_id in (select b.jurisdiction_id from board_next as b)
      and d.doc_date between current_date - 120 and current_date - 1
      and not (coalesce(d.meeting_title, '') ilike '%cancel%' and coalesce(d.meeting_title, '') ~* '{{ canceled_meeting_title_regex() }}')

    union all

    select m.jurisdiction_id, m.meeting_date, m.body_name, null, null
    from {{ ref('int_city_calendar_meeting') }} as m
    where m.jurisdiction_id in (select b.jurisdiction_id from board_next as b)
      and m.meeting_date between current_date - 120 and current_date - 1
      and not (m.body_name ilike '%cancel%' and m.body_name ~* '{{ canceled_meeting_title_regex() }}')
),

held_named as materialized (
    {{ upcoming_meeting_named_files('held') }}
),

held_shared as (
    {{ upcoming_meeting_shared_files('held') }}
),

held_key as (
    select
        h.*,
        {{ upcoming_meeting_body_key('h.body_name') }}                              as body_key,
        {{ upcoming_meeting_body_key('h.title') }}                                  as title_key
    from held as h
),

held_board as (
    select h.jurisdiction_id, h.meeting_date, {{ upcoming_meeting_plain_board('h.title_key') }} as board_key, h.agenda_url
    from held_key as h
    where h.title_key is not null

    union

    -- The body's name too, unless the title names another board ("Board of Adjustment" filed under "Planning & Zoning").
    select h.jurisdiction_id, h.meeting_date, {{ upcoming_meeting_plain_board('h.body_key') }}, h.agenda_url
    from held_key as h
    where h.body_key is not null
      and (h.title_key is null
           or position(h.body_key in h.title_key) > 0
           or h.title_key !~ '\m(board|commission|commissioners|committee|council|authority|trustees|court|agency|district)\M')
),

last_held as (
    select distinct on (h.jurisdiction_id, h.board_key)
        h.jurisdiction_id,
        h.board_key,
        h.meeting_date,
        case when s.agenda_url is null then nullif(i.items, '{}'::text[]) end       as items
    from held_board as h
    inner join board_next as b
        on b.jurisdiction_id = h.jurisdiction_id
       and b.board_key = h.board_key
    left join held_shared as s
        on s.jurisdiction_id = h.jurisdiction_id
       and s.agenda_url = h.agenda_url
    left join {{ source('bronze', 'bronze_meeting_agenda_item') }} as i
        on i.jurisdiction_id = h.jurisdiction_id
       and i.url_sha256 = encode(sha256(convert_to(h.agenda_url, 'UTF8')), 'hex')
    where h.board_key !~ '^(general|agendas?|regular|special|public|notices?|public notices?|public hearings?|legal notices.*|minutes|calendar|other|miscellaneous|boards and commissions|boards commissions.*)$'
    order by h.jurisdiction_id, h.board_key, h.meeting_date desc, (s.agenda_url is not null), coalesce(cardinality(i.items), 0) desc, h.agenda_url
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
    now()                                                                           as built_at,
    r.agenda_items::text[]                                                          as agenda_items,
    lh.meeting_date::date                                                           as last_meeting_date,
    lh.items::text[]                                                                as last_meeting_items
from meeting as r
inner join place as pl
    on pl.jurisdiction_id = r.jurisdiction_id
left join calendar_detail as cd
    on cd.jurisdiction_id = r.jurisdiction_id
   and cd.meeting_date = r.meeting_date
   and cd.body_key = {{ upcoming_meeting_body_key("coalesce(r.body_name, r.title, '')") }}
left join board_next as bn
    on bn.jurisdiction_id = r.jurisdiction_id
   and bn.board_key = r.board_key
   and bn.meeting_date = r.meeting_date
   and r.group_agenda_url is null
left join last_held as lh
    on lh.jurisdiction_id = bn.jurisdiction_id
   and lh.board_key = bn.board_key
   and lh.items is not null
   and lh.meeting_date >= r.meeting_date - 120
