{{
    config(
        materialized='table',
        indexes=[
          {'columns': ["cause_id"], 'type': 'btree'},
          {'columns': ["video_id"], 'type': 'btree'}
        ],
        pre_hook=[
          "set local enable_bitmapscan = off",
          "set local max_parallel_workers_per_gather = 4",
          "set local jit = off",
          "set local work_mem = '128MB'"
        ],
        tags=['intermediate', 'browse', 'transcripts', 'cause', 'keyword-fts']
    )
}}
{#- #3648: the SET LOCALs make the keyword match one parallel scan of the transcripts (as in
    int_transcript_keyword_topic, #2683) and keep the sorts in memory. They last only for this model's transaction. -#}

/*
int_transcript_keyword_cause — pure-SQL/dbt full-text CAUSE tagging of the FULL
transcript universe (~119k videos). The cause sibling of
int_transcript_keyword_topic.

WHY: causes had ZERO transcript coverage on the homepage Browse cards. The
existing keyword path (int_meeting_cause -> meeting_cause_link) is keyed on
event_meeting_id, which only exists for the ~6k AI-analyzed videos, so it never
reached the ~119k transcript universe. This model matches the SAME curated
EveryOrg cause keyword vocabulary (kept identical to int_meeting_cause for
consistency) against gold.event_documents.content_tsv directly.

NO LLM. Reuses gold.event_documents.content_tsv (populated for all transcript
videos) + its existing GIN index — no new tsvector/index built.

GRAIN: one row per (video_id, cause_id) — DISTINCT — carrying the place's
state_code + jurisdiction_name. Stamped link_type='transcript_keyword' by the
consuming mart so it is HONESTLY distinguishable from any AI-derived tag (these
are high-recall keyword hits — CLAUDE.md No Fabricated Data).

PRECISION STRATEGY (spot-checked): the EveryOrg cause vocabulary is mostly
single generic words ("school", "health", "youth"), so we REQUIRE >= 2 DISTINCT
keyword hits per (video, cause). One generic word is not a cause; two distinct
cause-vocabulary terms co-occurring is a defensible signal. Multi-word phrases
are matched as phrase queries; single words via plainto. Eyeballed
mental-health/education samples: on-topic at this threshold.

KEYWORD VOCABULARY: the keywords and their sanitized tsqueries live in
int_cause_phrase (#3648), kept byte-for-byte in sync with int_meeting_cause and
int_decision_cause (editorial civic vocabulary, NOT fabricated counts).

INJECTION SAFETY: each keyword goes through plainto_tsquery / phraseto_tsquery
('english', <kw>) in int_cause_phrase; no raw keyword text becomes a tsquery
operator.

PERFORMANCE (#3648): content_tsv lives in TOAST and Postgres does not keep a
detoasted value between calls, so matching `d.content_tsv @@ <keyword>` read
each transcript from TOAST once per keyword (119 times), rebuilt every keyword's
tsquery for every pair, and ran on one core (a CTE in the join): 36 min for a
full build on 2026-12-08. Now the tsqueries are a small table (int_cause_phrase),
each transcript is detoasted once (`unnest(array[content_tsv])`), and the match
reads event_documents directly, so it runs as one parallel scan. A hit counts
only when it comes from the video's chosen transcript (`doc`, the longest), as
before.

SOURCE : int_cause_phrase (keyword tsqueries), stg_everyorg__cause (cause
         id/name/icon/rank), event_documents
         (transcript, content_tsv, state_code, jurisdiction_name — read directly
         to avoid a DAG cycle with int_browse_entity_transcripts, which consumes
         this model).
TARGET : gold.int_transcript_keyword_cause (consumed by
         int_browse_entity_transcripts).
*/

with

cause_meta as (
    select cause_id, cause_name, icon, popularity_rank
    from {{ ref('stg_everyorg__cause') }}
),

transcript_place as (
    select distinct on (d.video_id)
        d.video_id,
        d.jurisdiction_name,
        d.state_code
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.state_code is not null
    order by d.video_id, d.content_length desc nulls last
),

-- The chosen transcript per video (the longest), keys only: no tsvector rides through this sort.
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_document_id
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
    order by d.video_id, d.content_length desc nulls last
),

-- One row per (transcript document, cause, keyword) that hit. No CTE is referenced inside this join, so it can run on
-- parallel workers. Hits from a video's other transcripts are dropped when joined to `doc` below.
raw_hit as materialized (
    select
        e.event_document_id,
        cp.cause_id,
        cp.keyword
    from (
        -- One TOAST fetch per transcript: a bare e.content_tsv in the join filter is fetched again for every keyword;
        -- ARRAY[] detoasts it once and the set-returning unnest keeps the subquery from being flattened.
        select e.event_document_id, unnest(array[e.content_tsv]) as tsv
        from {{ ref('event_documents') }} e
        where e.document_type = 'transcript'
          and e.video_id is not null
    ) e
    join {{ ref('int_cause_phrase') }} cp
        on e.tsv @@ cp.q
),

-- Keep hits from each video's chosen transcript only; count DISTINCT keywords per (video, cause).
scored as (
    select
        d.video_id,
        h.cause_id,
        count(distinct h.keyword) as n_keyword_hits
    from raw_hit h
    join doc d
        on d.event_document_id = h.event_document_id
    group by d.video_id, h.cause_id
)

select distinct
    s.video_id::text            as video_id,
    s.cause_id::text            as cause_id,
    cm.cause_name::text         as cause_name,
    cm.icon::text               as icon,
    cm.popularity_rank          as popularity_rank,
    tp.state_code::text         as state_code,
    tp.jurisdiction_name::text  as jurisdiction_name,
    s.n_keyword_hits::integer   as n_keyword_hits
from scored s
join transcript_place tp
    on tp.video_id = s.video_id
join cause_meta cm
    on cm.cause_id = s.cause_id
where s.n_keyword_hits >= 2
