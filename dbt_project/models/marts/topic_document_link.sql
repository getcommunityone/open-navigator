{{
    config(
        materialized='table',
        indexes=[
          {'columns': ['topic_id', 'state_code'], 'type': 'btree'},
          {'columns': ['jurisdiction_id', 'topic_id'], 'type': 'btree'},
          {'columns': ['event_meeting_document_id'], 'type': 'btree'},
          {'columns': ['topic_id', 'document_date'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'meeting-browse', 'topic', 'documents', 'keyword-fts'],
        contract={'enforced': true}
    )
}}

/*
public.topic_document_link — curated TOPIC <-> meeting agenda/minutes links (#4636),
carrying a VERBATIM, highlighted evidence passage. Complements topic_transcript_link
for governments that post minutes or agendas without video recordings (such as
Tuscaloosa County Commission's PowerDMS minutes).

SCOPE: curated topics only (int_topic_phrase.topic_source = 'curated'), respecting
curated_topic_link_rule.min_phrase_hits — the same keyword-phrase rule as
topic_transcript_link and int_openpublica_summary__topic. NO LLM.

PERFORMANCE (#4655): matching uses two GIN-backed phraseto_tsquery legs instead of
an OR + regex scan across multi-megabyte PDFs:
  1. Head leg: event_meeting_document.content_tsv @@ p.q with d.word_count > 0
     (un-TOASTed integer proxy for content is not null and btrim(content) <> '';
     verified 0/0 mismatch on dev 2026-12-18).
  2. Tail leg: int_meeting_document_tail_chunk.content_tsv @@ p.q for multi-word
     phrases on long PDFs (word_count >= 12,000), covering past Postgres's
     16,383-word tsvector position limit with exact phrase adjacency and stemming.
event_meeting_document.content is only read after linking, when cutting passages.

GRAIN: one row per (topic_id, event_meeting_document_id).
PK   : topic_document_link_id = md5(topic_id || '|' || event_meeting_document_id).
FK   : topic_id -> civicsearch_topic (enforced).
       event_meeting_document_id -> event_meeting_document (enforced).
       jurisdiction_id -> jurisdictions (enforced; NULL when the document carries a legacy slug).

PASSAGE: ts_headline('english', content, <OR of the topic's phrase tsqueries>)
with <mark>…</mark> around the matched words (the highlightSnippet convention).
Located first in a 3,000-char window around the first regex hit; falls back to
ts_headline over the full document text (capped at length(content) <= 200,000 chars)
when the window returns no <mark>.
Only documents whose BODY content yields a <mark> highlight are kept (so a
title/body_name-only hit never produces a row; for topics with min_phrase_hits >= 2,
title/body_name in event_meeting_document.content_tsv can contribute toward the
distinct-phrase count as long as at least one matched phrase sits in content).
Sensitive topics (#1135) pass screen_first_person_status; a screened quote becomes
NULL while the link stays.

SOURCE : int_topic_phrase, int_meeting_document_tail_chunk, curated_topic_link_rule,
         civicsearch_topic, event_meeting_document, jurisdictions.
TARGET : public.topic_document_link (served via publish_public_serving).
*/

{%- set hl_opts = "'MaxFragments=2, MinWords=12, MaxWords=35, FragmentDelimiter=\" … \", StartSel=<mark>, StopSel=</mark>'" -%}

with

topic_query as materialized (
    select
        p.topic_id,
        string_agg(distinct '(' || p.q::text || ')', ' | ') as tsq,
        string_agg(distinct p.kw_regex, '|') as kw_regex
    from {{ ref('int_topic_phrase') }} p
    where p.topic_source = 'curated'
    group by p.topic_id
),

rule as (
    select t.topic_id, r.min_phrase_hits
    from {{ ref('curated_topic_link_rule') }} r
    join {{ ref('civicsearch_topic') }} t on t.query_id = r.query_id
),

hit as (
    -- Leg 1: GIN Bitmap Index Scan on event_meeting_document.content_tsv (word_count > 0 avoids TOAST reads).
    select
        p.topic_id,
        d.event_meeting_document_id,
        p.keyword
    from {{ ref('int_topic_phrase') }} p
    join {{ ref('event_meeting_document') }} d
      on d.content_tsv @@ p.q
    where p.topic_source = 'curated'
      and d.word_count > 0
      and d.state_code is not null
      and d.document_type in ('agenda', 'minutes')

    union all

    -- Leg 2: GIN Bitmap Index Scan on overlapping tail chunks for long PDFs (word_count >= 12,000).
    select
        p.topic_id,
        c.event_meeting_document_id,
        p.keyword
    from {{ ref('int_topic_phrase') }} p
    join {{ ref('int_meeting_document_tail_chunk') }} c
      on c.content_tsv @@ p.q
    where p.topic_source = 'curated'
      and p.is_multi_word
),

link as materialized (
    select
        h.topic_id,
        h.event_meeting_document_id
    from hit h
    left join rule r on r.topic_id = h.topic_id
    group by h.topic_id, h.event_meeting_document_id, r.min_phrase_hits
    having count(distinct h.keyword) >= coalesce(r.min_phrase_hits, 1)
),

-- Compute pos and window_hl in materialized CTEs so Postgres never inlines regexp_instr or
-- ts_headline multiple times per row (the un-materialized Join Filter ran both up to 4x/row).
doc_pos as materialized (
    select
        l.topic_id,
        d.event_meeting_document_id,
        j.jurisdiction_id,
        d.state_code,
        coalesce(d.state, j.state_name) as state,
        d.doc_date,
        d.document_type,
        d.document_url,
        d.content,
        q.tsq,
        regexp_instr(d.content, q.kw_regex, 1, 1, 0, 'i') as pos
    from link l
    join {{ ref('event_meeting_document') }} d
      on d.event_meeting_document_id = l.event_meeting_document_id
    join topic_query q
      on q.topic_id = l.topic_id
    left join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = d.jurisdiction_id
),

doc_win as materialized (
    select
        p.topic_id,
        p.event_meeting_document_id,
        p.jurisdiction_id,
        p.state_code,
        p.state,
        p.doc_date,
        p.document_type,
        p.document_url,
        p.content,
        p.tsq,
        p.pos,
        case
            when p.pos > 0 then nullif(trim(ts_headline(
                'english',
                substr(p.content, greatest(1, p.pos - 1500), 3000),
                p.tsq::tsquery,
                {{ hl_opts }}
            )), '')
        end as window_hl
    from doc_pos p
),

passage as materialized (
    select
        md5(p.topic_id::text || '|' || p.event_meeting_document_id)::text as topic_document_link_id,
        p.topic_id::integer                                                as topic_id,
        p.event_meeting_document_id::text                                  as event_meeting_document_id,
        p.jurisdiction_id::text                                            as jurisdiction_id,
        p.state_code::text                                                 as state_code,
        p.state::text                                                      as state,
        p.doc_date::date                                                   as document_date,
        p.document_type::text                                              as document_type,
        p.document_url::text                                               as document_url,
        case
            when p.window_hl like '%<mark>%' then p.window_hl
            when length(p.content) <= 200000 then (
                select nullif(trim(f.hl), '')
                from (
                    select ts_headline('english', p.content, p.tsq::tsquery, {{ hl_opts }}) as hl
                ) f
                where f.hl like '%<mark>%'
            )
        end::text                                                          as evidence_passage,
        -- Words around the first mention (#1135): never served, used only by screen_first_person_status.
        case when p.pos > 0 then substr(p.content, greatest(1, p.pos - 400), 800) end as screen_context
    from doc_win p
)

select
    p.topic_document_link_id,
    p.topic_id,
    p.event_meeting_document_id,
    p.jurisdiction_id,
    p.state_code,
    p.state,
    p.document_date,
    p.document_type,
    p.document_url,
    ({{ screen_first_person_status('p.evidence_passage', 'p.topic_id', 'p.screen_context') }})::text as evidence_passage
from passage p
where p.evidence_passage like '%<mark>%'
