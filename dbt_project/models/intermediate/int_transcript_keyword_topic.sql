{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['video_id', 'topic_id'],
        on_schema_change='append_new_columns',
        indexes=[
          {'columns': ["topic_id"], 'type': 'btree'},
          {'columns': ["video_id"], 'type': 'btree'}
        ],
        pre_hook=[
          "{{ keyword_topic_scan_table() }}",
          "{{ keyword_scan_table() }}",
          "set local enable_bitmapscan = off",
          "set local max_parallel_workers_per_gather = 4",
          "set local jit = off",
          "set local work_mem = '128MB'",
          "set local statement_timeout = '2h'"
        ],
        post_hook=["{{ keyword_topic_sync() }}"],
        tags=['intermediate', 'browse', 'transcripts', 'topic', 'keyword-fts', 'incremental']
    )
}}
{#- #2683: the SET LOCALs make the phrase match one parallel scan of the transcripts; a GIN bitmap per phrase rechecks
    every candidate's positions and took hours. They last only for this model's transaction. #3648: jit off and
    work_mem 128MB, because the misestimated doc join turned on JIT (127 functions) and spilled its sort at 4 MB. -#}
{#- #2510: an incremental run scans only new or re-fetched transcripts (against every topic) and every transcript for
    topics whose keyword fingerprint changed. --vars '{full_run: true}' scans everything without a table swap. -#}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}
{#- #2620: leg 1 picks the transcripts the video scan log (int_transcript_keyword_scan) doesn't hold at this
    created_at, whatever their created_at. A high-water mark on created_at skipped every backfill older than the newest
    scanned transcript, so those never got a topic. The log is read by schema and name, not ref(), so this model doesn't
    depend on the model that writes it (that one depends on this one). It is a NOT EXISTS the planner turns into an
    anti-join: not an InitPlan, so the scan keeps its parallel workers (#3648). -#}
{%- set scan_log = this.schema ~ '.int_transcript_keyword_scan' -%}
{#- #2660: topics whose hash differs from the one recorded at their last scan (the scan log), with no link carrying the
    current hash. -#}
{%- set changed_topics -%}
array(
          select h.topic_id::text
          from {{ ref('int_topic_keyword_hash') }} h
          where not exists (
              select 1 from {{ this.schema }}.int_transcript_keyword_topic_scan l
              where l.topic_id = h.topic_id::text and l.topic_keyword_hash = h.topic_keyword_hash
          )
            and not exists (
              select 1 from {{ this }} t
              where t.topic_id = h.topic_id and t.topic_keyword_hash = h.topic_keyword_hash
          )
      )
{%- endset -%}

/*
int_transcript_keyword_topic — pure-SQL/dbt full-text TOPIC tagging of the FULL
transcript universe (~119k videos), NOT just the ~6k AI-analyzed event_meeting
grain. This is the high-recall keyword layer the homepage Browse cards needed:
the AI path (int_meeting_topic_civicsearch -> meeting_topic_link's
'civicsearch_topic'/'canonical_theme') only ever touches videos that became an
event_meeting, so topic transcript coverage was stuck at ~3k. This model matches
every texted transcript in gold.event_documents directly.

NO LLM. Reuses gold.event_documents.content_tsv (already populated for all
119,394 transcript videos) and its existing GIN index
(event_documents_content_tsv_idx) — no new tsvector/index is built.

GRAIN: one row per (video_id, topic_id) — DISTINCT — carrying the place's
state_code + jurisdiction_name (from int_browse_entity_transcripts' place leg) so
the link rolls up by state/place downstream. link_type is stamped
'transcript_keyword' by the consuming mart so it stays HONESTLY distinguishable
from the AI 'civicsearch_topic'/'canonical_theme' tags (these are high-recall /
lower-precision keyword hits, NOT AI themes — see CLAUDE.md No Fabricated Data).

PRECISION STRATEGY (spot-checked before materializing): the CivicSearch
keyword_stats vocabulary is generic ("house", "million", "officer"), so a loose
OR over single words matched ~100k/119k videos for EVERY topic — useless. We
therefore:
  1. keep ONLY multi-word phrases (>= 2 tokens) from keyword_stats — the
     specific, on-topic phrases ("affordable housing", "police chief"); single
     generic words are dropped.
  2. DROP procedural-boilerplate phrases that CivicSearch's keyword_stats include
     but that carry no topical meaning ("moving forward", "motion to adjourn",
     "floor is yours", "will faithfully" — present in 20k-66k meetings each and
     the dominant cause of over-matching on "Development projects" before the
     filter). See int_topic_phrase.
  3. match each phrase with phraseto_tsquery (ordered <-> phrase match, not loose
     AND), and
  4. REQUIRE >= 2 DISTINCT phrase hits per (video, topic). One incidental phrase
     is not a topic; two distinct on-topic phrases is a defensible signal.
Eyeballed ~housing/budget/police/mental-health samples: matches are genuinely
on-topic at this threshold.

CURATED TOPICS (issue #500, source = 'curated', e.g. "Data centers"): their
keywords are hand-picked SPECIFIC phrases ("data center", "hyperscale"), so steps
1 and 4 are relaxed for them: single-word keywords are kept and ONE phrase hit is
a match. This is the same rule question_transcript_link applies to curated
question aliases. CivicSearch topics keep the >= 2 rule.

INJECTION SAFETY: every phrase goes through phraseto_tsquery('english', <kw>),
which fully sanitizes free text into lexemes; no raw keyword becomes a tsquery
operator.

SOURCE : civicsearch_topic (keyword_stats[]), event_documents (transcript,
         content_tsv, state_code, jurisdiction_name — the same columns the
         bridge's place leg derives from; read here directly to avoid a DAG
         cycle with int_browse_entity_transcripts, which consumes this model).
TARGET : gold.int_transcript_keyword_topic (consumed by
         int_browse_entity_transcripts).

INCREMENTAL (#2510): each link carries topic_keyword_hash (int_topic_keyword_hash), doc_created_at (the transcript's
event_documents.created_at) and _scanned_at (this run). An incremental run scans the transcripts the video scan log
holds no row for (int_transcript_keyword_scan, #2620: one row per video scanned, matches or not, so a backfill with an
old created_at is picked up and a video with no topic isn't re-scanned), against every topic, plus every transcript for
topics whose hash changed or that have no links yet. The log is written by int_transcript_keyword_scan, built after
this model in the same run; if that run fails, the next run re-scans the same transcripts, which is safe. keyword_topic_sync() then removes links that a full rebuild would not produce (transcript gone or non-public,
old hash, re-fetched transcript) and refreshes the place. --vars '{full_run: true}' scans everything through the same
path, with no table swap.

PERFORMANCE (#2683): a 7-hour run on 2026-12-08 came from carrying every transcript's tsvector (8.3 GB) through a
DISTINCT ON sort and a CTE read three times, then matching phrases as a join filter over CTE scans, which are
parallel-restricted (one core). Now `doc` dedupes on keys only, the phrases are a small table (int_topic_phrase), and the phrase
match reads content_tsv straight from event_documents with no CTE in the join, so Postgres runs it as one parallel seq
scan. A hit counts only when it comes from the video's chosen transcript (`doc`, the longest), as before.

PERFORMANCE (#3648): content_tsv lives in TOAST (about 24 kB a transcript), and Postgres does not keep a detoasted value
between calls, so `e.content_tsv @@ vp.q` read each transcript from TOAST once per phrase (about 1,090 times), about
52 ms a transcript with the cache warm. Each raw_hit leg now detoasts it once in a subquery
(`unnest(array[e.content_tsv])`), about 4 ms a transcript, with the same hits; the plan stays
Gather > Nested Loop > ProjectSet > Parallel Seq Scan. Don't swap the unnest for OFFSET 0 or LATERAL: they detoast once
too, but the plan goes serial.
*/

with

-- Canonical transcript universe with its place state/jurisdiction, read
-- straight from event_documents (one row per transcript video_id). Only videos
-- that resolve to a place (state_code present) are kept, so every keyword-topic
-- link carries a real state_code + jurisdiction.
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

-- The chosen transcript per video (the longest), keys only: no tsvector rides through this sort (#2683).
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_document_id,
        d.created_at
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
    order by d.video_id, d.content_length desc nulls last
),

topic_hash as (
    select topic_id, topic_keyword_hash
    from {{ ref('int_topic_keyword_hash') }}
),

-- #1241: recordings Jev screened as government_other (media briefings,
-- ceremonies, interviews) or not_government (podcasts, news shows, streams)
-- are not public meetings. Unscreened recordings are kept conservatively,
-- matching public.meeting_video_kind (#1230). Reading stg_jev__video_meeting_kind
-- directly avoids a DAG cycle with meeting_video_kind (which reads topic_transcript_link).
non_public_meeting as (
    select video_id
    from {{ ref('stg_jev__video_meeting_kind') }}
    where meeting_kind not in ('government_meeting', 'town_hall')
),

-- One row per (transcript document, topic, phrase) candidate. No CTE is referenced inside the scan joins,
-- so each leg can run on parallel workers (#2683, #3648).
-- #3049: Postgres tsvector caps lexeme positions at 16,383, so phraseto_tsquery (<->) cannot match a multi-word
-- phrase past ~16,000 words (~2 hours). On long transcripts (content_length >= 60,000 chars, safely below 16,383
-- words), we also pass multi-word phrases whose plainto_tsquery (unordered AND) matches the already-detoasted tsvector
-- and verify them with a verbatim word-start regex (kw_regex) against event_documents.content via PK lookup.
raw_hit_candidates as materialized (
    select
        e.event_document_id,
        vp.topic_id,
        vp.topic_name,
        vp.topic_source,
        vp.keyword,
        vp.kw_regex,
        (e.tsv @@ vp.q) as phrase_ok
    from (
        -- #3648: one TOAST fetch per transcript. A bare e.content_tsv in the join filter is fetched again for every
        -- phrase; ARRAY[] detoasts it once and the set-returning unnest keeps the subquery from being flattened.
        select e.event_document_id, e.content_length, unnest(array[e.content_tsv]) as tsv
        from {{ ref('event_documents') }} e
        where e.document_type = 'transcript'
          and e.video_id is not null
          and e.content_tsv is not null
        {% if not full_scan %}
          -- #2660 leg 1, #2620: transcripts the scan log doesn't hold (new, backfilled with any created_at, or
          -- re-fetched), against every phrase.
          and not exists (
              select 1 from {{ scan_log }} sl
              where sl.video_id = e.video_id and sl.doc_created_at >= e.created_at
                and sl.content_length = e.content_length  -- #5193: text changed since the scan = scan again
          )
          -- #4582: with var keyword_scan_batch, only that many of them, newest first.
          {{ keyword_scan_batch(scan_log, 'e.video_id') }}
        {% endif %}
    ) e
    join {{ ref('int_topic_phrase') }} vp
        on e.tsv @@ vp.q
        or (e.content_length >= 60000 and vp.is_multi_word and e.tsv @@ vp.q_plain)
    {% if not full_scan %}

    union all

    -- #2660 leg 2: the older transcripts against only the changed topics' phrases. Changed means the topic's hash
    -- differs from the one recorded at its last scan (the scan log), and no link carries the current hash.
    select
        e.event_document_id,
        vp.topic_id,
        vp.topic_name,
        vp.topic_source,
        vp.keyword,
        vp.kw_regex,
        (e.tsv @@ vp.q) as phrase_ok
    from (
        -- #3648: one TOAST fetch per transcript, as in leg 1.
        select e.event_document_id, e.content_length, unnest(array[e.content_tsv]) as tsv
        from {{ ref('event_documents') }} e
        where e.document_type = 'transcript'
          and e.video_id is not null
          and e.content_tsv is not null
          -- #2620: scanned already (the scan log holds this transcript at this created_at).
          and exists (
              select 1 from {{ scan_log }} sl
              where sl.video_id = e.video_id and sl.doc_created_at >= e.created_at
                and sl.content_length = e.content_length  -- #5193: text changed since the scan = scan again
          )
          -- A one-time filter: with no changed topic, no transcript is read (the unnest would detoast every one).
          and cardinality({{ changed_topics }}) > 0
    ) e
    join {{ ref('int_topic_phrase') }} vp
        on e.tsv @@ vp.q
        or (e.content_length >= 60000 and vp.is_multi_word and e.tsv @@ vp.q_plain)
    -- An array computed once (an InitPlan), not an IN subquery, so the scan still runs on parallel workers.
    where vp.topic_id::text = any ({{ changed_topics }})
    {% endif %}
),

-- Keep direct phrase hits without reading content; verify long-transcript plainto_tsquery fallbacks with kw_regex (#3049).
-- Detoast event_documents.content once per candidate document (same ARRAY[]/unnest pattern as #3648).
raw_hit as (
    select
        c.event_document_id,
        c.topic_id,
        c.topic_name,
        c.topic_source,
        c.keyword
    from raw_hit_candidates c
    where c.phrase_ok

    union all

    select
        c.event_document_id,
        c.topic_id,
        c.topic_name,
        c.topic_source,
        c.keyword
    from (
        select d.event_document_id, unnest(array[d.content]) as content
        from {{ ref('event_documents') }} d
        where d.event_document_id in (
            select distinct event_document_id from raw_hit_candidates where not phrase_ok
        )
    ) d
    join raw_hit_candidates c
        on c.event_document_id = d.event_document_id
       and not c.phrase_ok
    where d.content ~* c.kw_regex
),

-- Keep hits from each video's chosen transcript only; count DISTINCT phrases per (video, topic).
scored as (
    select
        d.video_id,
        h.topic_id,
        max(h.topic_name)           as topic_name,
        max(h.topic_source)         as topic_source,
        count(distinct h.keyword)   as n_phrase_hits
    from raw_hit h
    join doc d
        on d.event_document_id = h.event_document_id
    group by d.video_id, h.topic_id
)

select distinct
    s.video_id::text            as video_id,
    s.topic_id::text            as topic_id,
    s.topic_name::text          as topic_name,
    coalesce(pc.state_code, tp.state_code)::text as state_code,  -- #5237: the reviewed state, when there is one
    tp.jurisdiction_name::text  as jurisdiction_name,
    s.n_phrase_hits::integer    as n_phrase_hits,
    th.topic_keyword_hash::text as topic_keyword_hash,
    dd.created_at::timestamp    as doc_created_at,
    '{{ run_started_at }}'::timestamptz as _scanned_at
from scored s
join transcript_place tp
    on tp.video_id = s.video_id
left join {{ ref('int_transcript_place_correction') }} pc
    on pc.video_id = s.video_id
join doc dd
    on dd.video_id = s.video_id
join topic_hash th
    on th.topic_id = s.topic_id::text
-- #2447: a curated topic can require more than one phrase (curated_topic_link_rule).
left join (
    select t.topic_id::text as topic_id, r.min_phrase_hits
    from {{ ref('curated_topic_link_rule') }} r
    join {{ ref('civicsearch_topic') }} t on t.query_id = r.query_id
) lr
    on lr.topic_id = s.topic_id::text
-- CivicSearch topics need >= 2 distinct phrases (generic vocabulary); a curated
-- topic's keywords are specific, so 1 hit is a match (as question_transcript_link
-- does for curated question aliases). Non-public recordings (#1241) are excluded
-- here so topic_transcript_link, browse_*_transcript_count, captions, maps, and
-- lists all count the same public meetings.
-- Curated topics need curated_topic_link_rule.min_phrase_hits where set (#2447: jobs and health care need 2).
where s.n_phrase_hits >= case when s.topic_source = 'curated' then coalesce(lr.min_phrase_hits, 1) else 2 end
  and not exists (
      select 1 from non_public_meeting npm where npm.video_id = s.video_id
  )
