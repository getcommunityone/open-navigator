{{ config(materialized='table', tags=['intermediate', 'data_centers', 'transcripts', 'openpublica']) }}

/*
    Open Publica transcript passages that say "data center" (#2904), the sibling of
    int_data_center_transcript__passage (YouTube).
    Grain: one row per (meeting_id, passage_index).

    A passage is a ~3-minute window of timed cues (passage_index = floor(start / 180)) from the
    transcript's segments; a transcript without timed segments is cut into 2,500-character windows of
    its text (passage_index = window number, start_seconds null). Only passages whose own text matches
    data_center_regex are kept. Speaker labels and names are never carried (stg_openpublica__transcript).

    DEDUP: a meeting that is also a YouTube recording we already read (meeting_openpublica.video_id in
    int_data_center_transcript__passage) is left out, so it counts once, as its YouTube reading.
    The cue windows are the same as the YouTube ones, so the rest of the data center pipeline reads both alike.
*/

with youtube_videos as (
    select distinct video_id from {{ ref('int_data_center_transcript__passage') }}
),

meetings as (
    select m.meeting_id
    from {{ ref('meeting_openpublica') }} as m
    where m.video_id is null
       or m.video_id not in (select video_id from youtube_videos)
),

candidates as (
    -- video_id is the macro's key column; here it holds the Open Publica meeting_id.
    select
        t.meeting_id                          as video_id,
        t.transcript_text                     as raw_text,
        case when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
             then t.segments end              as segments,
        null::text                            as caption_text_timed
    from {{ ref('stg_openpublica__transcript') }} as t
    inner join meetings as mm on mm.meeting_id = t.meeting_id
    where t.transcript_text ~* '{{ data_center_regex() }}'
),

cues as (
    {{ timed_transcript_cues('candidates') | indent(4) }}
),

timed_passages as (
    select
        video_id,
        floor(start_s / 180)::int           as passage_index,
        coalesce(
            min(start_s) filter (where cue_text ~* '{{ data_center_regex() }}'),
            min(start_s)
        )                                   as start_seconds,
        string_agg(nullif(btrim(regexp_replace(cue_text, '\s+', ' ', 'g')), ''), ' ' order by ord) as passage_text
    from cues
    group by 1, 2
),

untimed_passages as (
    select
        c.video_id,
        w.i                                 as passage_index,
        null::numeric                       as start_seconds,
        substr(c.raw_text, w.i * 2500 + 1, 2500) as passage_text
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
    video_id::text                          as meeting_id,
    passage_index::int                      as passage_index,
    start_seconds::numeric                  as start_seconds,
    passage_text::text                      as passage_text
from passages
where passage_text ~* '{{ data_center_regex() }}'
