{{ config(materialized='table', tags=['intermediate', 'topic', 'openpublica', 'keyword-fts']) }}

/*
    int_openpublica_summary__topic (#3265): curated topics that Open Publica's stored meeting summary names, for
    meetings the transcript match (int_transcript_keyword_topic) did NOT already tie to the topic.

    GRAIN: one row per (video_id = 'openpublica:' || meeting_id, topic_id). Curated topics only.
    A topic matches when the summary's text hits int_topic_phrase.q (the same phrases, the same
    curated_topic_link_rule.min_phrase_hits as the transcript match). A meeting whose own id, or whose YouTube
    recording (stg video_id), already has a transcript link for the topic is left out: this model holds only the
    links the summary ADDS.

    PRIVACY (AGENTS.md): the "Public Comments & Testimony" section names private residents in full. The topic is
    matched on the whole summary (a topic raised only in public comment still ties the meeting to it), but
    evidence_passage is cut with ts_headline from the summary WITH every public-comment-like section removed
    (public comment, public hearing, testimony, open forum, speakers, citizen/resident/audience comment). A hit that
    sits only in those sections keeps the link and leaves evidence_passage NULL. Section splitting follows
    int_openpublica_summary__bullet (#2772). Sensitive topics pass the first-person status screen as on
    topic_transcript_link. Never publish people names from a summary; this model carries none beyond that excerpt.

    PERF: summaries are turned into tsvectors once (materialized CTE), then matched phrase by phrase in one join.
*/

{%- set hl_opts = "'MaxFragments=2, MinWords=12, MaxWords=35, FragmentDelimiter=\" … \", StartSel=<mark>, StopSel=</mark>'" -%}

with

m as (
    select meeting_id, video_id as recording_video_id, summary
    from {{ ref('stg_openpublica__meetings') }}
    where summary is not null and length(summary) > 0
),

-- Summary split at its headings; sections that can quote private residents are dropped from the passage text.
parts as (
    select m.meeting_id, p.part, p.part_ord,
        lower(trim(regexp_replace(split_part(p.part, E'\n', 1), '^[\s#*]+|[\s*:]+$', '', 'g'))) as heading,
        (p.part ~ '^[ ]{0,3}#{1,6}[ \t]') as is_heading
    from m
    cross join lateral regexp_split_to_table(m.summary, E'\\n(?=[ ]{0,3}#{1,6}[ \\t])') with ordinality as p(part, part_ord)
),

safe_text as (
    select
        meeting_id,
        string_agg(part, E'\n' order by part_ord) as safe_summary
    from parts
    where not (
        is_heading
        and heading ~ '(public\s+(comment|hearing|testimony|input|forum|participation)|testimon|open\s+forum|speakers?\M|citizen|resident|audience|oral\s+communication|petition|visitors?)'
    )
    group by meeting_id
),

doc as materialized (
    select m.meeting_id, m.recording_video_id, 'openpublica:' || m.meeting_id as video_id,
           to_tsvector('english', m.summary) as tsv
    from m
),

hit as materialized (
    select d.meeting_id, d.recording_video_id, d.video_id, p.topic_id, p.keyword
    from doc d
    join {{ ref('int_topic_phrase') }} p
        on d.tsv @@ p.q
    where p.topic_source = 'curated'
),

scored as (
    select
        h.meeting_id, h.recording_video_id, h.video_id, h.topic_id,
        count(distinct h.keyword)                        as n_phrase_hits,
        string_agg(distinct h.keyword, ', ')             as matched_keywords
    from hit h
    group by 1, 2, 3, 4
),

topic_query as (
    select
        p.topic_id,
        string_agg(distinct '(' || p.q::text || ')', ' | ') as tsq
    from {{ ref('int_topic_phrase') }} p
    where p.topic_source = 'curated'
    group by p.topic_id
),

rule as (
    select t.topic_id, r.min_phrase_hits
    from {{ ref('curated_topic_link_rule') }} r
    join {{ ref('civicsearch_topic') }} t on t.query_id = r.query_id
),

new_link as (
    select s.*
    from scored s
    left join rule r on r.topic_id = s.topic_id
    where s.n_phrase_hits >= coalesce(r.min_phrase_hits, 1)
      and not exists (
          select 1 from {{ ref('int_transcript_keyword_topic') }} k
          where k.topic_id = s.topic_id::text
            and k.video_id = s.video_id
      )
      -- #3697: a second plain NOT EXISTS, not IN (a, b), so the planner can hash both.
      and not exists (
          select 1 from {{ ref('int_transcript_keyword_topic') }} k
          where k.topic_id = s.topic_id::text
            and k.video_id = s.recording_video_id
      )
),

cut as (
    select
        n.video_id, n.meeting_id, n.topic_id, n.n_phrase_hits, n.matched_keywords,
        (select nullif(trim(f.hl), '')
         from (select ts_headline('english', st.safe_summary, q.tsq::tsquery, {{ hl_opts }}) as hl) f
         where f.hl like '%<mark>%') as passage
    from new_link n
    join topic_query q on q.topic_id = n.topic_id
    left join safe_text st on st.meeting_id = n.meeting_id
)

select
    c.video_id::text                                  as video_id,
    c.meeting_id::text                                as meeting_id,
    c.topic_id::integer                               as topic_id,
    c.n_phrase_hits::integer                          as n_phrase_hits,
    c.matched_keywords::text                          as matched_keywords,
    ({{ screen_first_person_status('c.passage', 'c.topic_id') }})::text as evidence_passage
from cut c
