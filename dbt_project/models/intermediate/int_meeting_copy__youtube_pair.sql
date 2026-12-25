{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        on_schema_change='fail',
        tags=['intermediate', 'transcripts', 'meeting_key'],
        pre_hook=["set local work_mem = '1GB'", "set local enable_nestloop = off"],
        indexes=[
            {'columns': ['short_id', 'long_id'], 'unique': True},
            {'columns': ['long_id']}
        ]
    )
}}

/*
    How much of one YouTube transcript is also in another of the same group (#3272): the evidence
    int_meeting_copy__youtube calls two videos one recording on.

    GRAIN: one row per pair of videos in a group of int_meeting_copy__youtube_group. PK: (short_id, long_id).
      short_id / long_id = the video with the shorter / longer transcript.
    Two videos whose titles give different part numbers are not compared: they are two halves, not two copies.

    SCORE: both transcripts are cut to lower-case letters and digits. 60 passages of 40 characters, evenly spaced
    through the shorter one, are looked for word for word in the longer one; score = the share found. A clip of a longer
    video scores as high as a full copy, which a comparison of openings and endings would miss. Null when the shorter
    transcript has fewer than 1,500 characters: a minute of set phrases proves nothing.
    Measured 2026-12-23 on 4,661 pairs: 2,645 score under 0.05, 1,792 score 0.40 or more, 224 lie between.

    enable_nestloop is off because Postgres expects one candidate pair and then re-reads every transcript for each of the
    thousands there are (stopped after 25 minutes on 2026-12-23).

    INCREMENTAL: only pairs not scored yet are read (the first build of every pair took 4 minutes; a night adds few). A
    pair is scored once: a transcript replaced later keeps the score of the first one. No LLM.
*/

{%- set probes = 60 -%}
{%- set probe_chars = 40 -%}
{%- set min_chars = 1500 %}

with candidate as materialized (
    select a.video_id as a_id, b.video_id as b_id
    from {{ ref('int_meeting_copy__youtube_group') }} as a
    join {{ ref('int_meeting_copy__youtube_group') }} as b
        on b.jurisdiction_id = a.jurisdiction_id
       and b.meeting_date = a.meeting_date
       and b.base_title = a.base_title
       and a.video_id < b.video_id
    where (a.part_no is null or b.part_no is null or a.part_no = b.part_no)
    {% if is_incremental() %}
      and not exists (select 1 from {{ this }} as t where t.short_id = a.video_id and t.long_id = b.video_id)
      and not exists (select 1 from {{ this }} as t where t.short_id = b.video_id and t.long_id = a.video_id)
    {% endif %}
),

wanted as (
    select a_id as video_id from candidate
    union
    select b_id from candidate
),

doc as materialized (
    select
        n.video_id,
        n.words,
        length(n.words) as chars
    from (
      select x.video_id, trim(regexp_replace(lower(x.content), '[^a-z0-9]+', ' ', 'g')) as words
      from (
        select distinct on (d.video_id) d.video_id, d.content
        from {{ ref('event_documents') }} as d
        join wanted as w on w.video_id = d.video_id
        where d.document_type = 'transcript' and d.content is not null
        order by d.video_id, d.content_length desc nulls last
      ) as x
    ) as n
),

sized as (
    select
        case when (da.chars, c.a_id) < (db.chars, c.b_id) then c.a_id else c.b_id end as short_id,
        case when (da.chars, c.a_id) < (db.chars, c.b_id) then c.b_id else c.a_id end as long_id
    from candidate as c
    join doc as da on da.video_id = c.a_id
    join doc as db on db.video_id = c.b_id
)

select
    s.short_id::text              as short_id,
    s.long_id::text               as long_id,
    ds.chars::integer     as short_chars,
    dl.chars::integer     as long_chars,
    (case when ds.chars >= {{ min_chars }} then (
        select round(count(*) filter (where strpos(
            dl.words,
            substr(ds.words, 1 + (i * (ds.chars - {{ probe_chars }}) / {{ probes - 1 }})::integer, {{ probe_chars }})
        ) > 0) / {{ probes }}.0, 4)
        from generate_series(0, {{ probes - 1 }}) as i
    ) end)::numeric               as score
from sized as s
join doc as ds on ds.video_id = s.short_id
join doc as dl on dl.video_id = s.long_id
