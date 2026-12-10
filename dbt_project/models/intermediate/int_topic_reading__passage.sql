{{ config(materialized='table', tags=['intermediate', 'unit_readings', 'transcripts', 'openpublica'],
          indexes=[{'columns': ['topic_slug', 'state_code', 'video_id']}]) }}

/*
    int_topic_reading__passage (#3025): passages of a recording that say one of a topic's keywords, for the topics and
    states in seed unit_reading_scope. The sibling of int_data_center_transcript__passage and
    int_data_center_openpublica__passage, for every other topic.
    Grain: one row per (topic_slug, video_id, passage_index). An Open Publica meeting's video_id is
    'openpublica:<meeting_id>', as in topic_transcript_link.

    Which recordings: those topic_transcript_link ties to the topic in the state, so the recordings here are the ones
    the topic's pages already count. An Open Publica meeting that is also a YouTube recording linked to the same topic
    is left out, so it counts once, as its YouTube recording.

    A passage is a ~3-minute window of timed cues (passage_index = floor(start / 180)); a transcript with no timed
    cues is cut into 2,500-character windows (start_seconds null). Only passages whose own words match the topic's
    keyword_regex are kept. start_seconds is the first cue in the passage that says a keyword, else its first cue.
    evidence is up to 700 characters of the passage around its first keyword: what the unit builder shows a reader
    for a passage with no speaker turn. Speaker labels and names are never carried.
*/

with scope as (
    select s.topic_slug, upper(s.state_code) as state_code, t.topic_id, t.keyword_regex
    from {{ ref('unit_reading_scope') }} as s
    inner join {{ ref('int_topic_reading__topic') }} as t on t.topic_slug = s.topic_slug
),

linked_all as (
    select distinct
        sc.topic_slug, sc.topic_id, sc.keyword_regex, sc.state_code,
        l.video_id::text as video_id,
        (case when l.video_id like 'openpublica:%' then 'openpublica' else 'youtube' end) as source,
        (case when l.video_id like 'openpublica:%' then substr(l.video_id, 13) end)       as meeting_id
    from scope as sc
    inner join {{ ref('topic_transcript_link') }} as l
        on l.topic_id = sc.topic_id and l.state_code = sc.state_code
),

linked as (
    select a.*
    from linked_all as a
    left join {{ ref('meeting_openpublica') }} as m
        on a.source = 'openpublica' and m.meeting_id = a.meeting_id
    where a.source = 'youtube'
       or m.video_id is null
       or not exists (
            select 1 from linked_all as y
            where y.source = 'youtube' and y.topic_slug = a.topic_slug and y.video_id = m.video_id
       )
),

youtube_candidates as (
    select distinct on (t.video_id)
        t.video_id::text                                    as video_id,
        t.raw_text::text                                    as raw_text,
        case when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
             then t.segments end                            as segments,
        nullif(trim(t.caption_text_timed), '')::text        as caption_text_timed
    from {{ source('bronze', 'bronze_event_youtube_transcript') }} as t
    where t.video_id in (select video_id from linked where source = 'youtube')
      and lower(coalesce(trim(t.transcript_source), '')) not like 'excluded:%'
      and lower(coalesce(trim(t.transcript_source), '')) not like 'tombstone:%'
    order by t.video_id, length(coalesce(t.raw_text, '')) desc
),

openpublica_candidates as (
    select
        ('openpublica:' || t.meeting_id)::text              as video_id,
        t.transcript_text::text                             as raw_text,
        case when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
             then t.segments end                            as segments,
        null::text                                          as caption_text_timed
    from {{ ref('stg_openpublica__transcript') }} as t
    where t.meeting_id in (select meeting_id from linked where source = 'openpublica')
),

candidates as (
    select * from youtube_candidates
    union all
    select * from openpublica_candidates
),

cues as (
    {{ timed_transcript_cues('candidates') | indent(4) }}
),

timed_passages as (
    select
        l.topic_slug,
        c.video_id,
        floor(c.start_s / 180)::int         as passage_index,
        coalesce(
            min(c.start_s) filter (where c.cue_text ~* l.keyword_regex),
            min(c.start_s)
        )                                   as start_seconds,
        string_agg(nullif(btrim(regexp_replace(c.cue_text, '\s+', ' ', 'g')), ''), ' ' order by c.ord) as passage_text
    from cues as c
    inner join linked as l on l.video_id = c.video_id
    group by 1, 2, 3
),

untimed_passages as (
    select
        l.topic_slug,
        c.video_id,
        w.i                                 as passage_index,
        null::numeric                       as start_seconds,
        substr(c.raw_text, w.i * 2500 + 1, 2500) as passage_text
    from candidates as c
    inner join linked as l on l.video_id = c.video_id
    cross join lateral generate_series(0, (length(c.raw_text) - 1) / 2500) as w(i)
    where c.raw_text is not null
      and not exists (select 1 from cues as u where u.video_id = c.video_id)
),

passages as (
    select p.*, l.topic_id, l.keyword_regex, l.state_code, l.source, l.meeting_id
    from (
        select * from timed_passages
        union all
        select * from untimed_passages
    ) as p
    inner join linked as l on l.topic_slug = p.topic_slug and l.video_id = p.video_id
    where p.passage_text ~* l.keyword_regex
),

located as (
    select
        p.*,
        length(p.passage_text)                                                as passage_chars,
        greatest(1, regexp_instr(p.passage_text, p.keyword_regex, 1, 1, 0, 'i') - 300) as cut_from
    from passages as p
),

videos as (
    (select distinct on (e.video_id)
        e.video_id::text                     as video_id,
        nullif(trim(e.title), '')            as meeting_title,
        -- A video dated in the future has a wrong source date (#472): unknown is better than wrong.
        case when e.event_date::date > current_date then null else e.event_date::date end as meeting_date,
        nullif(trim(e.jurisdiction_id), '')  as jurisdiction_id,
        nullif(trim(e.jurisdiction_name), '') as jurisdiction_name
    from {{ ref('event_youtube_with_jurisdiction') }} as e
    where e.video_id in (select video_id from linked where source = 'youtube')
    order by e.video_id, e.jurisdiction_id nulls last)

    union all

    select
        ('openpublica:' || m.meeting_id)::text,
        nullif(trim(m.title), ''),
        case when m.meeting_date > current_date then null else m.meeting_date end,
        nullif(trim(m.jurisdiction_id), ''),
        nullif(trim(m.jurisdiction_name), '')
    from {{ ref('meeting_openpublica') }} as m
    where m.meeting_id in (select meeting_id from linked where source = 'openpublica')
),

known_jurisdictions as (
    select jurisdiction_id, name as jurisdiction_name from {{ ref('jurisdictions') }}
)

select
    x.topic_slug::text                                              as topic_slug,
    x.topic_id::integer                                             as topic_id,
    x.source::text                                                  as source,
    x.meeting_id::text                                              as meeting_id,
    x.video_id::text                                                as video_id,
    x.state_code::text                                              as state_code,
    j.jurisdiction_id::text                                         as jurisdiction_id,
    coalesce(v.jurisdiction_name, j.jurisdiction_name)::text        as jurisdiction_name,
    v.meeting_date::date                                            as meeting_date,
    v.meeting_title::text                                           as meeting_title,
    x.passage_index::int                                            as passage_index,
    x.start_seconds::numeric(12, 3)                                 as start_seconds,
    -- Up to 700 characters around the first keyword, without the half words a cut leaves at either end.
    btrim(regexp_replace(
        regexp_replace(
            substr(x.passage_text, x.cut_from, 700),
            (case when x.cut_from > 1 then '^\S*\s+' else '^\s+' end), ''
        ),
        (case when x.cut_from + 700 <= x.passage_chars then '\s+\S*$' else '\s+$' end), ''
    ))::text                                                        as evidence
from located as x
left join videos as v on v.video_id = x.video_id
left join known_jurisdictions as j on j.jurisdiction_id = v.jurisdiction_id
