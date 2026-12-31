/*
public.place_transcribed_meeting — transcribed meetings dated 2025-01-01 or later that a place's own meeting list
shows (#4605). GET /api/meetings?jurisdiction_id=…&sort=recent reads it next to meeting_browse (analyzed),
recent_transcribed_meeting (the last 180 days, with evidence) and the Open Publica leg (meeting_openpublica).

WHY: a place's list showed only analyzed meetings and transcripts from the last 180 days, so a place whose meetings we
hold from earlier in 2025-26 had an empty list (Philadelphia: 90 recorded meetings in 2025-26, none listed).

SOURCE OF MEETINGS (#4658): int_recorded_meeting, the recorded-meeting catalog that recorded_meeting_year counts for
every share. It places every dated transcript from every source (YouTube captions, LocalView, Granicus, archive.org, Open Publica)
in a government, and gates junk channels and student events. Until #4658 this model read only the YouTube catalog
(event_youtube_with_jurisdiction), so 17,478 placed 2025-on meetings in 716 places, mostly LocalView videos, never
reached their place's list. A place's list and its trend denominator are now the same meetings.

INCLUSION:
  * in int_recorded_meeting with a jurisdiction_id (it keeps one only when jurisdictions knows it); a video in the
    YouTube catalog keeps that catalog's place (reviewed attribution overrides, #526, the place the topic maps use);
    or, as a fallback
    so nothing the list showed before drops off, a 2025-on transcript whose video is in the YouTube catalog
    (event_youtube_with_jurisdiction), placed by that catalog: it covers transcripts newer than the last
    int_recorded_meeting build and catalog rows without an ID;
  * dated 2025-01-01 or later and not later than today at build time (the API re-checks today at request time);
  * its title names a public meeting (meeting_title_regex);
  * NOT analyzed: its video_id is not in event_meeting (the API also hides any video meeting_browse serves);
  * a meeting placed only by event_documents (LocalView, Granicus: not in the YouTube catalog, or in it under another
    place; not Open Publica) is listed only when its title names its own place, and a title naming "<place> County" only on a county: LocalView
    files a regional channel's videos under one town (New Brunswick NJ held Linden, Edison and Middlesex College
    meetings, #4658); a title naming "<place> Township" only on a town;
  * an archive.org recording ('ia:<identifier>', #5700) is listed under the government int_internet_archive__meeting_place
    read from its title or channel, so the title need not name the place; one that is another copy of a meeting
    (meeting_source_map) is left out, because the main copy is listed;
  * not an Open Publica meeting (meeting_openpublica, not in_our_archive): the town page lists those in its own Open
    Publica section (OpenPublicaMeetingsSection, GET /api/openpublica/meetings?jurisdiction_id=…), and the meetings
    API's Open Publica leg (include_openpublica, state and city lists) drops a card whose video_id this model lists,
    so a meeting never shows twice on one page.

No transcript text and no evidence passage: title, date, place and the recording link only. video_url is the
transcript's own link (event_documents), else the YouTube catalog's, else a watch URL built only for a YouTube id.
This model feeds no trend and no denominator.

GRAIN: one row per video_id.
PK   : video_id.
FK   : jurisdiction_id -> jurisdictions (not null).

SOURCE : int_recorded_meeting, event_documents, event_youtube_with_jurisdiction, event_meeting, meeting_openpublica,
         meeting_source_map, jurisdictions.
TARGET : public.place_transcribed_meeting (served via publish_public_serving).
*/

with

recorded_catalog as (
    select r.video_id, r.meeting_date, r.title, r.jurisdiction_id, r.jurisdiction_name, r.state_code, r.state
    from {{ ref('int_recorded_meeting') }} as r
    where r.meeting_date >= date '2025-01-01'
      and r.meeting_date <= current_date
),

-- The pre-#4658 path, kept as a fallback so no meeting the list showed before drops off: a 2025-on transcript whose
-- video passes the YouTube catalog's junk-channel gate. It covers transcripts newer than the last int_recorded_meeting
-- build (3,432 on 2026-12-18) and catalog rows without an ID that the YouTube catalog places (361).
youtube_transcript as materialized (
    select distinct on (d.video_id)
        d.video_id,
        nullif(trim(d.event_title), '') as event_title,
        d.event_date
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.event_date >= date '2025-01-01'
      and d.event_date <= current_date
    order by d.video_id, d.content_length desc nulls last
),

-- The YouTube catalog is an expensive view: read it once, for these videos only, and reuse it below.
youtube_catalog as materialized (
    select distinct on (y.video_id::text)
        y.video_id::text                      as video_id,
        nullif(trim(y.title), '')             as title,
        nullif(trim(y.video_url), '')         as video_url,
        nullif(trim(y.city), '')              as city,
        nullif(trim(y.jurisdiction_id), '')   as jurisdiction_id,
        nullif(trim(y.jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(y.state_code), '')        as state_code,
        nullif(trim(y.state), '')             as state
    from {{ ref('event_youtube_with_jurisdiction') }} as y
    where y.video_id in (
        select video_id from youtube_transcript
        union
        select video_id from recorded_catalog
    )
    order by y.video_id::text
),

youtube_placed as (
    select
        c.video_id,
        coalesce(t.event_title, c.title) as title,
        t.event_date                     as meeting_date,
        c.jurisdiction_id,
        c.jurisdiction_name,
        c.state_code,
        c.state
    from youtube_catalog as c
    join youtube_transcript as t on t.video_id = c.video_id
),

recorded_all as (
    -- The catalog's meetings. A video in the YouTube catalog keeps that catalog's place, which carries the reviewed
    -- attribution overrides (#526) and is the place meeting_video_jurisdiction and the topic maps use; the recorded
    -- catalog places the rest (LocalView, Granicus, Open Publica).
    select c.video_id, c.meeting_date,
           -- The catalog's title, else the YouTube title when only that one names a public meeting.
           case when coalesce(c.title, '') !~* '{{ meeting_title_regex() }}' and yt.title ~* '{{ meeting_title_regex() }}'
                then yt.title else c.title end                 as title,
           coalesce(yt.jurisdiction_id, c.jurisdiction_id)     as jurisdiction_id,
           case when yt.jurisdiction_id is not null then yt.jurisdiction_name else c.jurisdiction_name end
                                                               as jurisdiction_name,
           case when yt.jurisdiction_id is not null then yt.state_code else c.state_code end as state_code,
           case when yt.jurisdiction_id is not null then yt.state else c.state end           as state
    from recorded_catalog as c
    left join youtube_placed as yt on yt.video_id = c.video_id

    union all

    select yp.video_id, yp.meeting_date, yp.title, yp.jurisdiction_id, yp.jurisdiction_name, yp.state_code, yp.state
    from youtube_placed as yp
    where not exists (select 1 from recorded_catalog as c where c.video_id = yp.video_id)
),

recorded as (
    select *
    from recorded_all
    where jurisdiction_id is not null
      and title ~* '{{ meeting_title_regex() }}'
),

analyzed as (
    select distinct video_id
    from {{ ref('event_meeting') }}
    where video_id is not null
),

-- Open Publica meetings the town page lists in its own Open Publica section (and the meetings API's Open Publica leg).
openpublica_listed as (
    select distinct 'openpublica:' || o.meeting_id::text as video_id
    from {{ ref('meeting_openpublica') }} as o
    where not o.in_our_archive
      and o.jurisdiction_id is not null
),

archive_copy as (
    select k.source_id as video_id
    from {{ ref('meeting_source_map') }} as k
    where k.source = 'internet_archive' and k.meeting_key <> k.source_id
),

transcript as (
    select distinct on (d.video_id)
        d.video_id,
        nullif(trim(d.video_url), '') as video_url,
        nullif(trim(d.city), '')      as city
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.video_id in (select video_id from recorded)
    order by d.video_id, d.content_length desc nulls last
),

video as (
    select c.video_id, c.video_url, c.city, c.jurisdiction_id
    from youtube_catalog as c
),

placed as (
    select
        r.video_id::text                                                    as video_id,
        r.title::text                                                       as meeting_title,
        r.meeting_date::date                                                as meeting_date,
        j.jurisdiction_id::text                                             as jurisdiction_id,
        coalesce(r.jurisdiction_name, j.name)::text                         as jurisdiction_name,
        coalesce(v.city, t.city)::text                                      as city,
        coalesce(r.state_code, j.state_code)::text                          as state_code,
        coalesce(r.state, j.state_name)::text                               as state,
        coalesce(
            t.video_url,
            v.video_url,
            case when r.video_id ~ '^[A-Za-z0-9_-]{11}$'
                 then 'https://www.youtube.com/watch?v=' || r.video_id end
        )::text                                                             as video_url
    from recorded as r
    join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = r.jurisdiction_id
    -- The place's name as a title would say it: no "(balance)" note and no trailing type word.
    cross join lateral (
        select lower(trim(regexp_replace(
            regexp_replace(j.name, '\s*\(.*\)$', ''),
            '\s+(city|town|village|borough|township|county|metropolitan government.*)$', '', 'i'
        ))) as short_name
    ) as j_name
    left join transcript as t on t.video_id = r.video_id
    left join video as v on v.video_id = r.video_id
    where r.video_id not in (select video_id from analyzed)
      and r.video_id not in (select video_id from openpublica_listed)
      and r.video_id not in (select video_id from archive_copy)
      -- A Vimeo recording is listed by place_platform_meeting, whose card opens the page that plays it (#5915). Listed
      -- here too, it would be dropped there as a repeat, and its card here has no page.
      and r.video_id not like 'vimeo:%'
      -- Precision gate for meetings placed only by event_documents (not in the YouTube catalog under this place, not Open Publica,
      -- which is placed by its crosswalk). LocalView files a regional channel's videos under one town (New Brunswick
      -- NJ held Linden, Edison and Middlesex College meetings), so such a meeting is listed only when its title names
      -- its own place, and a title naming "<place> County" only on a county.
      and (
          -- The YouTube catalog places it in the same government (its junk-channel and attribution checks hold).
          v.jurisdiction_id = r.jurisdiction_id
          or r.video_id like 'openpublica:%'
          or r.video_id like 'ia:%'
          or (
              length(j_name.short_name) >= 3
              and position(j_name.short_name in lower(r.title)) > 0
              and (j.jurisdiction_type = 'county' or position(j_name.short_name || ' county' in lower(r.title)) = 0)
              and (j.jurisdiction_type = 'town' or position(j_name.short_name || ' township' in lower(r.title)) = 0)
          )
      )
)

-- A meeting with no recording link has nothing to open: leave it out (video_url is not null).
select *
from placed
where video_url is not null
