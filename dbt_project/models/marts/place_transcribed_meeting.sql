/*
public.place_transcribed_meeting — transcribed meetings dated 2025-01-01 or later that a place's own meeting list
shows (#4605). GET /api/meetings?jurisdiction_id=…&sort=recent reads it next to meeting_browse (analyzed) and
recent_transcribed_meeting (the last 180 days, with evidence).

WHY: a place's list showed only analyzed meetings and transcripts from the last 180 days, so a place whose meetings we
hold from earlier in 2025-26 had an empty list (Philadelphia: 90 recorded meetings in 2025-26, none listed).

INCLUSION (the same gates as recent_transcribed_meeting, a longer window):
  * a transcript in event_documents (document_type = 'transcript');
  * the junk-channel gate: the video is in event_youtube_with_jurisdiction;
  * its title names a public meeting (meeting_title_regex);
  * NOT analyzed: its video_id is not in event_meeting (the API also hides any video meeting_browse serves);
  * dated 2025-01-01 or later and not later than today at build time (the API re-checks today at request time);
  * its place resolves in jurisdictions (a place list needs the place: rows without one are left out).

No transcript text and no evidence passage: title, date, place and the recording link only. This model feeds no trend
and no denominator (recorded_meeting_year is built from its own sources; trends stay shares of recorded meetings).
LocalView's 2006-2023 meetings fall before the window.

GRAIN: one row per video_id.
PK   : video_id.
FK   : jurisdiction_id -> jurisdictions (not null).

SOURCE : event_documents, event_youtube_with_jurisdiction, event_meeting, jurisdictions.
TARGET : public.place_transcribed_meeting (served via publish_public_serving).
*/

with

-- One transcript per video: the longest, the same canonical pick recent_transcribed_meeting uses.
transcript as (
    select distinct on (d.video_id)
        d.video_id,
        nullif(trim(d.event_title), '') as event_title,
        d.event_date,
        nullif(trim(d.video_url), '')   as video_url,
        nullif(trim(d.city), '')        as city
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.event_date >= date '2025-01-01'
      and d.event_date <= current_date
    order by d.video_id, d.content_length desc nulls last
),

analyzed as (
    select distinct video_id
    from {{ ref('event_meeting') }}
    where video_id is not null
),

-- Junk-channel gate + resolved place.
video as (
    select
        y.video_id::text                             as video_id,
        nullif(trim(y.title), '')                    as title,
        nullif(trim(y.video_url), '')                as video_url,
        nullif(trim(y.jurisdiction_id), '')          as jurisdiction_id,
        nullif(trim(y.jurisdiction_name), '')        as jurisdiction_name,
        nullif(trim(y.city), '')                     as city,
        nullif(trim(y.state_code), '')               as state_code,
        nullif(trim(y.state), '')                    as state
    from {{ ref('event_youtube_with_jurisdiction') }} y
    where y.video_id in (select video_id from transcript)
)

select
    t.video_id::text                                                        as video_id,
    coalesce(t.event_title, v.title)::text                                  as meeting_title,
    t.event_date::date                                                      as meeting_date,
    j.jurisdiction_id::text                                                 as jurisdiction_id,
    coalesce(v.jurisdiction_name, j.name)::text                             as jurisdiction_name,
    coalesce(v.city, t.city)::text                                          as city,
    coalesce(v.state_code, j.state_code)::text                              as state_code,
    coalesce(v.state, j.state_name)::text                                   as state,
    coalesce(t.video_url, v.video_url, 'https://www.youtube.com/watch?v=' || t.video_id)::text as video_url
from transcript t
join video v
    on v.video_id = t.video_id
join {{ ref('jurisdictions') }} j
    on j.jurisdiction_id = v.jurisdiction_id
where t.video_id not in (select video_id from analyzed)
  and coalesce(t.event_title, v.title) ~* '{{ meeting_title_regex() }}'
