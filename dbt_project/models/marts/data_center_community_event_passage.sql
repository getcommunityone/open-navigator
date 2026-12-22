{{ config(materialized='table', tags=['marts', 'data_centers', 'serving', 'transcripts']) }}

/*
    The words said in a company-hosted data center meeting's own recording (#552).
    Grain: one row per (community_event_id, passage_index): a ~3-minute window of timed
    caption cues (passage_index = floor(start / 180)), or, when a transcript has no timing,
    a 2,500-character window of its text (start_seconds null).

    Which recordings count: a confirmed event whose recording_url is a YouTube video that a
    youtube_search source row of that event calls source_role 'recording' (the company's
    or the community's own upload). A video that any source row calls 'news_coverage' (a TV
    or radio channel's report about the meeting) is never read as the meeting's transcript,
    and a link that only an article carries is left out until it is checked the same way.

    Captions come from bronze.bronze_event_youtube_transcript, written by
    `python -m ingestion.data_centers.video_search --fetch-captions` (#549). Transcripts
    marked excluded or tombstone are skipped. The text is the captions' own words, cue texts
    joined in order; the caption tool's pause notes are dropped. watch_url jumps to the
    window's first second. Search reads passage_text the way it reads event_documents.
*/

with events as (
    select
        e.community_event_id,
        e.title,
        e.event_date,
        e.host_name,
        e.project_name,
        e.jurisdiction_id,
        e.city,
        e.state_code,
        e.state,
        e.recording_url,
        substring(e.recording_url from '(?:v=|youtu\.be/|/live/)([A-Za-z0-9_-]{11})') as video_id
    from {{ ref('data_center_community_event') }} as e
    where e.status = 'confirmed'
      and e.recording_url ~ '(youtube\.com|youtu\.be)'
),

own_recordings as (
    select e.*
    from events as e
    where e.video_id is not null
      and exists (
          select 1
          from {{ ref('data_center_community_event_source') }} as s
          where s.community_event_id = e.community_event_id
            and s.source = 'youtube_search'
            and s.source_role = 'recording'
            and s.url = e.recording_url
      )
      and not exists (
          select 1
          from {{ ref('data_center_community_event_source') }} as s
          where s.source_role = 'news_coverage'
            and substring(s.url from '(?:v=|youtu\.be/|/live/)([A-Za-z0-9_-]{11})') = e.video_id
      )
),

candidates as (
    select distinct on (trim(t.video_id))
        trim(t.video_id)::text                                  as video_id,
        {{ strip_inline_timestamps('t.raw_text') }}::text       as raw_text,
        case
            when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
                then t.segments
        end                                                     as segments,
        nullif(trim(t.caption_text_timed), '')::text            as caption_text_timed
    from {{ source('bronze', 'bronze_event_youtube_transcript') }} as t
    where trim(t.video_id) in (select video_id from own_recordings)
      and lower(coalesce(trim(t.transcript_source), '')) not like 'excluded:%'
      and lower(coalesce(trim(t.transcript_source), '')) not like 'tombstone:%'
      and nullif(trim(t.raw_text), '') is not null
    order by trim(t.video_id), t.id desc
),

cues as (
    {{ timed_transcript_cues('candidates') | indent(4) }}
),

timed_passages as (
    select
        video_id,
        floor(start_s / 180)::int                                as passage_index,
        min(timing_source)                                       as timing_source,
        min(start_s)                                             as start_seconds,
        string_agg(nullif(btrim(regexp_replace(cue_text, '\s+', ' ', 'g')), ''), ' ' order by ord) as passage_text
    from cues
    group by 1, 2
),

untimed_passages as (
    select
        c.video_id,
        w.i                                                      as passage_index,
        null::text                                               as timing_source,
        null::numeric                                            as start_seconds,
        substr(c.raw_text, w.i * 2500 + 1, 2500)                 as passage_text
    from candidates as c
    cross join lateral generate_series(0, (length(c.raw_text) - 1) / 2500) as w(i)
    where not exists (select 1 from cues as u where u.video_id = c.video_id)
),

passages as (
    select * from timed_passages
    union all
    select * from untimed_passages
)

select
    md5(r.community_event_id || '|' || p.passage_index::text)::text            as community_event_passage_id,
    r.community_event_id::text                                                 as community_event_id,
    r.video_id::text                                                           as video_id,
    r.recording_url::text                                                      as video_url,
    p.passage_index::int                                                       as passage_index,
    p.timing_source::text                                                      as timing_source,
    p.start_seconds::numeric                                                   as start_seconds,
    (case
        when p.start_seconds is not null
            then 'https://www.youtube.com/watch?v=' || r.video_id || '&t=' || floor(p.start_seconds)::int::text || 's'
        else 'https://www.youtube.com/watch?v=' || r.video_id
    end)::text                                                                 as watch_url,
    p.passage_text::text                                                       as passage_text,
    r.title::text                                                              as event_title,
    r.event_date::date                                                         as event_date,
    r.host_name::text                                                          as host_name,
    r.project_name::text                                                       as project_name,
    r.jurisdiction_id::text                                                    as jurisdiction_id,
    r.city::text                                                               as city,
    r.state_code::text                                                         as state_code,
    r.state::text                                                              as state
from passages as p
inner join own_recordings as r on r.video_id = p.video_id
where p.passage_text is not null and btrim(p.passage_text) <> ''
