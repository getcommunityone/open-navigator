{{ config(materialized='table', tags=['intermediate', 'shelters', 'transcripts'], post_hook=["analyze {{ this }}"]) }}

/*
    Transcript passages that talk about homelessness or help for people without homes (#2317).
    Grain: one row per (video_id, passage_index).

    Passages are cut as in int_data_center_transcript__passage: a ~3-minute window of timed
    caption cues (passage_index = floor(start / 180)), or a 2,500-character window of raw_text
    when the transcript has no timing. passage_text is the transcript's own words.
    Only passages whose own text says one of the help words (homeless_help_regex) are kept.
    start_seconds is the first cue in the passage that says one, else the passage's first cue.
*/

{%- set help_re = homeless_help_regex() %}

with candidates as (
    select * from {{ ref('stg_event_youtube_transcript__homeless') }}
),

cues as (
    {{ timed_transcript_cues('candidates') | indent(4) }}
),

timed_passages as (
    select
        video_id,
        floor(start_s / 180)::int           as passage_index,
        min(timing_source)                  as timing_source,
        coalesce(
            min(start_s) filter (where cue_text ~* '{{ help_re }}'),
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
        null::text                          as timing_source,
        null::numeric                       as start_seconds,
        substr(c.raw_text, w.i * 2500 + 1, 2500) as passage_text
    from candidates as c
    cross join lateral generate_series(0, (length(c.raw_text) - 1) / 2500) as w(i)
    where c.raw_text is not null
      and not exists (select 1 from cues as u where u.video_id = c.video_id)
),

passages as (
    select * from timed_passages
    union all
    select * from untimed_passages
)

select
    video_id::text                          as video_id,
    passage_index::int                      as passage_index,
    timing_source::text                     as timing_source,
    start_seconds::numeric                  as start_seconds,
    passage_text::text                      as passage_text
from passages
where passage_text ~* '{{ help_re }}'
