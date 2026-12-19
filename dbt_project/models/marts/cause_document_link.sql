{{
    config(
        materialized='table',
        indexes=[
          {'columns': ['cause_id', 'state_code'], 'type': 'btree'},
          {'columns': ['jurisdiction_id', 'cause_id'], 'type': 'btree'},
          {'columns': ['event_meeting_document_id'], 'type': 'btree'},
          {'columns': ['cause_id', 'document_date'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'cause', 'documents', 'keyword-fts'],
        contract={'enforced': true}
    )
}}

/*
gold.cause_document_link — EveryOrg CAUSE <-> meeting agenda/minutes links (#545).
Sibling of int_transcript_keyword_cause and meeting_cause_link for governments that
post agendas or minutes without video transcripts (such as Legistar, CivicPlus,
CivicClerk, PowerDMS, and Granicus).

SCOPE: curated EveryOrg cause keyword vocabulary (int_cause_phrase, kept in sync
with int_meeting_cause and int_decision_cause), requiring >= 2 DISTINCT keyword hits
per (cause_id, event_meeting_document_id) — the same precision threshold as
int_transcript_keyword_cause and int_decision_cause. NO LLM. NO YouTube junk-channel
gate (applies only to YouTube transcripts).

PERFORMANCE: mirrors topic_document_link (#4655), using two GIN-backed tsquery legs:
  1. Head leg: event_meeting_document.content_tsv @@ cp.q with d.word_count > 0.
  2. Tail leg: int_meeting_document_tail_chunk.content_tsv @@ cp.q for multi-word
     cause phrases on long PDFs (word_count >= 12,000), covering past Postgres's
     16,383-word tsvector position limit.

NO QUOTE COLUMN: stores link counts and document metadata only (no verbatim passage),
so sensitive cause topics (health, humanitarian, women, etc.) carry no first-person quote.

GRAIN: one row per (cause_id, event_meeting_document_id).
PK   : cause_document_link_id = md5(cause_id || '|' || event_meeting_document_id).
FK   : cause_id -> stg_everyorg__cause (dbt relationships test; view has no DDL PK).
       event_meeting_document_id -> event_meeting_document (enforced).
       jurisdiction_id -> jurisdictions (enforced; NULL when the document carries a legacy slug).

SOURCE : int_cause_phrase, stg_everyorg__cause, event_meeting_document,
         int_meeting_document_tail_chunk, jurisdictions.
TARGET : gold.cause_document_link.
*/

with

hit as (
    -- Leg 1: GIN Bitmap Index Scan on event_meeting_document.content_tsv (word_count > 0 avoids TOAST reads).
    select
        cp.cause_id,
        d.event_meeting_document_id,
        cp.keyword
    from {{ ref('int_cause_phrase') }} cp
    join {{ ref('event_meeting_document') }} d
      on d.content_tsv @@ cp.q
    where d.word_count > 0
      and d.state_code is not null
      and d.document_type in ('agenda', 'minutes')

    union all

    -- Leg 2: GIN Bitmap Index Scan on overlapping tail chunks for long PDFs (word_count >= 12,000).
    select
        cp.cause_id,
        c.event_meeting_document_id,
        cp.keyword
    from {{ ref('int_cause_phrase') }} cp
    join {{ ref('int_meeting_document_tail_chunk') }} c
      on c.content_tsv @@ cp.q
    where array_length(regexp_split_to_array(trim(cp.keyword), '[\s-]+'), 1) >= 2
),

scored as (
    select
        h.cause_id,
        h.event_meeting_document_id,
        count(distinct h.keyword)::integer as n_keyword_hits
    from hit h
    group by h.cause_id, h.event_meeting_document_id
    having count(distinct h.keyword) >= 2
)

select
    md5(s.cause_id || '|' || s.event_meeting_document_id)::text as cause_document_link_id,
    c.cause_id::text                                            as cause_id,
    d.event_meeting_document_id::text                           as event_meeting_document_id,
    j.jurisdiction_id::text                                     as jurisdiction_id,
    d.state_code::text                                          as state_code,
    coalesce(d.state, j.state_name)::text                       as state,
    d.doc_date::date                                            as document_date,
    d.document_type::text                                       as document_type,
    d.document_url::text                                        as document_url,
    s.n_keyword_hits::integer                                   as n_keyword_hits
from scored s
join {{ ref('stg_everyorg__cause') }} c
  on c.cause_id = s.cause_id
join {{ ref('event_meeting_document') }} d
  on d.event_meeting_document_id = s.event_meeting_document_id
left join {{ ref('jurisdictions') }} j
  on j.jurisdiction_id = d.jurisdiction_id
