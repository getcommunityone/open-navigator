{{
    config(
        materialized='table',
        pre_hook=[
            "set local work_mem = '128MB'",
            "set local jit = off"
        ],
        tags=['intermediate', 'policy-questions', 'transcript', 'keyword-fts']
    )
}}

/*
    Match evidence for each policy question <-> transcript match (#499).
    Grain: one row per (question_id, video_id) of int_question_transcript_link__match.

    evidence      verbatim transcript passage with the question's alias words marked by
                  ts_headline (<mark>…</mark>, MaxFragments=1, MaxWords=40, MinWords=15).
    start_seconds the moment to jump to; null when the transcript is untimed.

    Timed (caption segments): cues are cut into ~3-minute windows (floor(start / 180));
    the first window whose text matches the question's alias query is the passage, and
    start_seconds is the first cue in it (alone, or joined with the next cue so a phrase
    split across two cues counts) that matches, else the window's start.
    Untimed: ts_headline over the whole transcript text.

    Built in the local warehouse, where event_documents has the full text; production
    Neon's event_documents has none (#496), so the passage travels on
    question_transcript_link. NO LLM.

    PERFORMANCE (#555):
      1. linked_doc_id sorts keys only (video_id, event_document_id) — no TOAST content
         or segments JSONB rides through the DISTINCT ON sort.
      2. windows_tsv aggregates each video's caption cues into ~3-minute windows inside a
         per-video LATERAL subquery instead of materializing ~22M cue rows across all videos.
      3. timed unrolls only the chosen window's cues inside a per-match LATERAL subquery.
      4. untimed anti-joins timed_pick (not timed), avoiding redundant ts_headline work.
*/

with

scored as (
    select * from {{ ref('int_question_transcript_link__match') }}
),

valid as (
    select
        md5(primary_theme || '|' || canonical_text)                  as question_id,
        nullif(phraseto_tsquery('english', trim(a))::text, '')       as pq
    from {{ ref('curated_policy_questions') }},
         unnest(string_to_array(aliases, '|')) as a
    where trim(coalesce(a, '')) <> ''
),

-- One OR-tsquery per question over all its alias phrases: what ts_headline marks
-- and what picks the passage.
question_query as materialized (
    select question_id, string_agg('(' || pq || ')', ' | ')::tsquery as q
    from valid
    where pq is not null
    group by question_id
),

-- The longest transcript per linked video, keys only: no TOAST content/segments in the sort (#555).
linked_doc_id as materialized (
    select distinct on (d.video_id)
        d.video_id,
        d.event_document_id
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id in (select distinct video_id from scored)
      and d.content_tsv is not null
    order by d.video_id, d.content_length desc nulls last
),

-- ~3-minute windows aggregated per video inside LATERAL (avoids materializing ~22M cue rows, #555),
-- each window lexed ONCE.
windows_tsv as materialized (
    select
        ld.video_id,
        ld.event_document_id,
        w.window_index,
        w.window_start,
        w.passage_text,
        to_tsvector('english', coalesce(w.passage_text, '')) as tsv
    from linked_doc_id ld
    join {{ ref('event_documents') }} d
      on d.event_document_id = ld.event_document_id
    cross join lateral (
        select
            floor((s.cue ->> 'start')::numeric / 180)::int as window_index,
            min((s.cue ->> 'start')::numeric)              as window_start,
            string_agg(
                nullif(btrim(regexp_replace(coalesce(s.cue ->> 'text', ''), '\s+', ' ', 'g')), ''),
                ' ' order by s.ord
            )                                              as passage_text
        from jsonb_array_elements(d.segments) with ordinality as s(cue, ord)
        where (s.cue ->> 'start') ~ '^[0-9]+(\.[0-9]+)?$'
        group by floor((s.cue ->> 'start')::numeric / 180)::int
    ) w
    where jsonb_typeof(d.segments) = 'array'
),

-- First window per (question, video) whose own words match the alias query.
timed_pick as materialized (
    select distinct on (s.question_id, s.video_id)
        s.question_id,
        s.video_id,
        w.event_document_id,
        w.window_index,
        w.window_start,
        w.passage_text,
        qq.q
    from scored s
    join question_query qq on qq.question_id = s.question_id
    join windows_tsv w on w.video_id = s.video_id
    where w.tsv @@ qq.q
    order by s.question_id, s.video_id, w.window_index
),

-- Unroll only the chosen window's cues per (question, video) inside LATERAL, pairing each
-- cue with the next so a phrase split across two cues still counts.
timed as (
    select
        t.question_id,
        t.video_id,
        coalesce(ts.start_s, t.window_start)                            as start_seconds,
        ts_headline('english', t.passage_text, t.q,
            'StartSel=<mark>, StopSel=</mark>, MaxFragments=1, MaxWords=40, MinWords=15')
                                                                        as evidence
    from timed_pick t
    join {{ ref('event_documents') }} d
      on d.event_document_id = t.event_document_id
    left join lateral (
        select min(cp.start_s) as start_s
        from (
            select
                wc.start_s,
                wc.cue_text || ' ' || coalesce(lead(wc.cue_text) over (order by wc.ord), '') as cue_pair_text
            from (
                select
                    s.ord,
                    (s.cue ->> 'start')::numeric                                            as start_s,
                    btrim(regexp_replace(coalesce(s.cue ->> 'text', ''), '\s+', ' ', 'g'))  as cue_text
                from jsonb_array_elements(d.segments) with ordinality as s(cue, ord)
                where (s.cue ->> 'start') ~ '^[0-9]+(\.[0-9]+)?$'
                  and case
                          when (s.cue ->> 'start') ~ '^[0-9]+(\.[0-9]+)?$'
                          then floor((s.cue ->> 'start')::numeric / 180)::int
                      end = t.window_index
            ) wc
        ) cp
        where to_tsvector('english', cp.cue_pair_text) @@ t.q
    ) ts on true
),

-- No timed window matched (no segments, or the match is only in the text): the
-- whole transcript text, with no jump time.
untimed as (
    select
        s.question_id,
        s.video_id,
        null::numeric                                                   as start_seconds,
        ts_headline('english', d.content, qq.q,
            'StartSel=<mark>, StopSel=</mark>, MaxFragments=1, MaxWords=40, MinWords=15')
                                                                        as evidence
    from scored s
    join question_query qq on qq.question_id = s.question_id
    join linked_doc_id ld on ld.video_id = s.video_id
    join {{ ref('event_documents') }} d
      on d.event_document_id = ld.event_document_id
    where d.content is not null
      and not exists (
          select 1 from timed_pick t
          where t.question_id = s.question_id and t.video_id = s.video_id
      )
),

evidence as (
    select * from timed
    union all
    select * from untimed
)

select
    question_id::text                   as question_id,
    video_id::text                      as video_id,
    evidence::text                      as evidence,
    start_seconds::numeric(12, 3)       as start_seconds
from evidence
