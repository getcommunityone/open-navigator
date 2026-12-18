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

GRAIN: one row per (topic_id, event_meeting_document_id).
PK   : topic_document_link_id = md5(topic_id || '|' || event_meeting_document_id).
FK   : topic_id -> civicsearch_topic (enforced).
       event_meeting_document_id -> event_meeting_document (enforced).
       jurisdiction_id -> jurisdictions (enforced; NULL when the document carries a legacy slug).

PASSAGE: ts_headline('english', content, <OR of the topic's phrase tsqueries>)
with <mark>…</mark> around the matched words (the highlightSnippet convention).
Located first in a 3,000-char window around the first regex hit; falls back to
ts_headline over the full document text when the window returns no <mark>.
Only documents whose BODY content yields a <mark> highlight are kept (so a
title/body_name-only hit never produces a row; for topics with min_phrase_hits >= 2,
title/body_name in event_meeting_document.content_tsv can contribute toward the
distinct-phrase count as long as at least one matched phrase sits in content). Sensitive topics (#1135)
pass screen_first_person_status; a screened quote becomes NULL while the link stays.

SOURCE : int_topic_phrase, curated_topic_link_rule, civicsearch_topic,
         event_meeting_document, jurisdictions.
TARGET : public.topic_document_link (served via publish_public_serving).
*/

{%- set hl_opts = "'MaxFragments=2, MinWords=12, MaxWords=35, FragmentDelimiter=\" … \", StartSel=<mark>, StopSel=</mark>'" -%}

with

phrases as materialized (
    select
        p.topic_id,
        p.keyword,
        p.q,
        p.q_plain,
        p.is_multi_word,
        p.kw_regex
    from {{ ref('int_topic_phrase') }} p
    where p.topic_source = 'curated'
),

topic_query as materialized (
    select
        p.topic_id,
        string_agg(distinct '(' || p.q::text || ')', ' | ') as tsq,
        string_agg(distinct p.kw_regex, '|') as kw_regex
    from phrases p
    group by p.topic_id
),

rule as (
    select t.topic_id, r.min_phrase_hits
    from {{ ref('curated_topic_link_rule') }} r
    join {{ ref('civicsearch_topic') }} t on t.query_id = r.query_id
),

docs as materialized (
    select
        d.event_meeting_document_id,
        d.jurisdiction_id,
        d.state_code,
        d.state,
        d.doc_date,
        d.document_type,
        d.document_url,
        d.content,
        d.content_tsv
    from {{ ref('event_meeting_document') }} d
    where d.content is not null
      and btrim(d.content) <> ''
      and d.content_tsv is not null
      and d.state_code is not null
      and d.document_type in ('agenda', 'minutes')
),

hit as materialized (
    select
        p.topic_id,
        d.event_meeting_document_id,
        p.keyword
    from docs d
    join phrases p
      on d.content_tsv @@ p.q
      or (p.is_multi_word and d.content_tsv @@ p.q_plain and d.content ~* p.kw_regex)
),

link as (
    select
        h.topic_id,
        h.event_meeting_document_id
    from hit h
    left join rule r on r.topic_id = h.topic_id
    group by h.topic_id, h.event_meeting_document_id, r.min_phrase_hits
    having count(distinct h.keyword) >= coalesce(r.min_phrase_hits, 1)
),

passage as (
    select
        md5(l.topic_id::text || '|' || d.event_meeting_document_id)::text as topic_document_link_id,
        l.topic_id::integer                                                as topic_id,
        d.event_meeting_document_id::text                                  as event_meeting_document_id,
        j.jurisdiction_id::text                                            as jurisdiction_id,
        d.state_code::text                                                 as state_code,
        coalesce(d.state, j.state_name)::text                              as state,
        d.doc_date::date                                                   as document_date,
        d.document_type::text                                              as document_type,
        d.document_url::text                                               as document_url,
        case
            when h.window_hl like '%<mark>%' then h.window_hl
            else (
                select nullif(trim(f.hl), '')
                from (
                    select ts_headline('english', d.content, q.tsq::tsquery, {{ hl_opts }}) as hl
                ) f
                where f.hl like '%<mark>%'
            )
        end::text                                                          as evidence_passage,
        -- Words around the first mention (#1135): never served, used only by screen_first_person_status.
        case when p.pos > 0 then substr(d.content, greatest(1, p.pos - 400), 800) end as screen_context
    from link l
    join docs d
      on d.event_meeting_document_id = l.event_meeting_document_id
    join topic_query q
      on q.topic_id = l.topic_id
    left join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = d.jurisdiction_id
    cross join lateral (
        select regexp_instr(d.content, q.kw_regex, 1, 1, 0, 'i') as pos
    ) p
    cross join lateral (
        select case
            when p.pos > 0 then nullif(trim(ts_headline(
                'english',
                substr(d.content, greatest(1, p.pos - 1500), 3000),
                q.tsq::tsquery,
                {{ hl_opts }}
            )), '')
        end as window_hl
    ) h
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
