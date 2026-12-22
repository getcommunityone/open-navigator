{{
    config(
        materialized='table',
        indexes=[
          {'columns': ['question_id', 'state_code'], 'type': 'btree'},
          {'columns': ['jurisdiction_id', 'question_id'], 'type': 'btree'},
          {'columns': ['event_meeting_document_id'], 'type': 'btree'},
          {'columns': ['question_id', 'document_date'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'policy-questions', 'documents', 'keyword-fts'],
        contract={'enforced': true}
    )
}}

/*
public.question_document_link — curated policy QUESTION <-> meeting agenda/minutes links (#545),
carrying a VERBATIM, highlighted evidence passage. Sibling of question_transcript_link and
topic_document_link for governments that post agendas or minutes without video transcripts
(such as Legistar, CivicPlus, CivicClerk, PowerDMS, and Granicus).

SCOPE: curated policy questions only (curated_policy_questions seed), matching the same
pipe-delimited alias phrases as question_transcript_link (1 phrase hit suffices). NO LLM.
NO YouTube junk-channel gate: event_youtube_with_jurisdiction applies only to YouTube
transcripts in int_question_transcript_link__match, never to platform meeting documents.

PERFORMANCE: mirrors topic_document_link (#4655), using two GIN-backed phraseto_tsquery legs:
  1. Head leg: event_meeting_document.content_tsv @@ qa.q with d.word_count > 0.
  2. Tail leg: int_meeting_document_tail_chunk.content_tsv @@ qa.q for multi-word
     alias phrases on long PDFs (word_count >= 12,000), covering past Postgres's
     16,383-word tsvector position limit.
event_meeting_document.content is only read after linking, when cutting passages.

GRAIN: one row per (question_id, event_meeting_document_id).
PK   : question_document_link_id = md5(question_id || '|' || event_meeting_document_id).
FK   : question_id -> policy_question (enforced).
       event_meeting_document_id -> event_meeting_document (enforced).
       jurisdiction_id -> jurisdictions (enforced; NULL when the document carries a legacy slug).

PASSAGE: ts_headline('english', content, <OR of the question's alias tsqueries>) with
<mark>…</mark> around matched words (highlightSnippet convention). First tries a
3,000-char window around the first regex hit; falls back to full content (capped at
length(content) <= 200,000 chars). Only documents whose BODY content yields a <mark>
highlight are kept.

PRIVACY (#1135): the immigration question ('Should the jurisdiction cooperate with federal
immigration enforcement?') passes first_person_status_regex() over the passage and 400 chars
on either side of the first mention; a screened passage becomes NULL while the link stays.

SOURCE : curated_policy_questions, policy_question, event_meeting_document,
         int_meeting_document_tail_chunk, jurisdictions.
TARGET : gold.question_document_link.
*/

{%- set hl_opts = "'MaxFragments=2, MinWords=12, MaxWords=35, FragmentDelimiter=\" … \", StartSel=<mark>, StopSel=</mark>'" -%}
{%- set sensitive_question_ids = "md5('public_safety|Should the jurisdiction cooperate with federal immigration enforcement?')" -%}

with

raw_alias as (
    select
        md5(primary_theme || '|' || canonical_text) as question_id,
        trim(a)                                     as alias
    from {{ ref('curated_policy_questions') }},
         unnest(string_to_array(aliases, '|')) as a
    where trim(coalesce(a, '')) <> ''
),

question_alias as materialized (
    select
        question_id,
        alias,
        phraseto_tsquery('english', alias) as q,
        (array_length(regexp_split_to_array(alias, '[\s-]+'), 1) >= 2) as is_multi_word,
        '\m' || regexp_replace(
            regexp_replace(
                regexp_replace(alias, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'),
                '[\s-]+', ' ', 'g'
            ),
            ' ', '[\\s-]+', 'g'
        ) as kw_regex
    from raw_alias
    where nullif(phraseto_tsquery('english', alias)::text, '') is not null
),

question_query as materialized (
    select
        qa.question_id,
        string_agg(distinct '(' || qa.q::text || ')', ' | ') as tsq,
        string_agg(distinct qa.kw_regex, '|') as kw_regex
    from question_alias qa
    group by qa.question_id
),

hit as (
    -- Leg 1: GIN Bitmap Index Scan on event_meeting_document.content_tsv (word_count > 0 avoids TOAST reads).
    select
        qa.question_id,
        d.event_meeting_document_id,
        qa.alias
    from question_alias qa
    join {{ ref('event_meeting_document') }} d
      on d.content_tsv @@ qa.q
    where d.word_count > 0
      and d.state_code is not null
      and d.document_type in ('agenda', 'minutes')

    union all

    -- Leg 2: GIN Bitmap Index Scan on overlapping tail chunks for long PDFs (word_count >= 12,000).
    select
        qa.question_id,
        c.event_meeting_document_id,
        qa.alias
    from question_alias qa
    join {{ ref('int_meeting_document_tail_chunk') }} c
      on c.content_tsv @@ qa.q
    where qa.is_multi_word
),

link as materialized (
    select
        h.question_id,
        h.event_meeting_document_id,
        count(distinct h.alias)::integer as n_alias_hits
    from hit h
    group by h.question_id, h.event_meeting_document_id
),

doc_pos as materialized (
    select
        l.question_id,
        l.n_alias_hits,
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
    join question_query q
      on q.question_id = l.question_id
    left join {{ ref('jurisdictions') }} j
      on j.jurisdiction_id = d.jurisdiction_id
),

doc_win as materialized (
    select
        p.question_id,
        p.n_alias_hits,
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
        md5(p.question_id || '|' || p.event_meeting_document_id)::text as question_document_link_id,
        p.question_id::text                                            as question_id,
        p.event_meeting_document_id::text                              as event_meeting_document_id,
        p.jurisdiction_id::text                                        as jurisdiction_id,
        p.state_code::text                                             as state_code,
        p.state::text                                                  as state,
        p.doc_date::date                                               as document_date,
        p.document_type::text                                          as document_type,
        p.document_url::text                                           as document_url,
        p.n_alias_hits::integer                                        as n_alias_hits,
        case
            when p.window_hl like '%<mark>%' then p.window_hl
            when length(p.content) <= 200000 then (
                select nullif(trim(f.hl), '')
                from (
                    select ts_headline('english', p.content, p.tsq::tsquery, {{ hl_opts }}) as hl
                ) f
                where f.hl like '%<mark>%'
            )
        end::text                                                      as evidence_passage,
        -- Words around the first mention (#1135): never stored, used only by first_person_status_regex().
        case when p.pos > 0 then substr(p.content, greatest(1, p.pos - 400), 800) end as screen_context
    from doc_win p
)

select
    p.question_document_link_id,
    p.question_id,
    p.event_meeting_document_id,
    p.jurisdiction_id,
    p.state_code,
    p.state,
    p.document_date,
    p.document_type,
    p.document_url,
    p.n_alias_hits,
    case
        when p.question_id in ({{ sensitive_question_ids }})
         and (
             regexp_replace(p.evidence_passage, '</?mark>', '', 'g') ~* {{ first_person_status_regex() }}
             or coalesce(p.screen_context, '') ~* {{ first_person_status_regex() }}
         )
        then null
        else p.evidence_passage
    end::text                                                          as evidence_passage
from passage p
where p.evidence_passage like '%<mark>%'
