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
        pre_hook=["{{ keyword_topic_scan_table() }}"],
        post_hook=["{{ keyword_topic_sync() }}"],
        tags=['intermediate', 'browse', 'transcripts', 'topic', 'keyword-fts', 'incremental']
    )
}}
{#- #2510: an incremental run scans only new or re-fetched transcripts (against every topic) and every transcript for
    topics whose keyword fingerprint changed. --vars '{full_run: true}' scans everything without a table swap. -#}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}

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
     filter). See stop_phrase below.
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
event_documents.created_at) and _scanned_at (this run). An incremental run scans transcripts newer than the highest
doc_created_at already scanned, against every topic, plus every transcript for topics whose hash changed or that have no
links yet. keyword_topic_sync() then removes links that a full rebuild would not produce (transcript gone or non-public,
old hash, re-fetched transcript) and refreshes the place. --vars '{full_run: true}' scans everything through the same
path, with no table swap.
*/

with

-- Procedural-boilerplate phrases to exclude: present in 20k-66k meetings, carry
-- no topical meaning. Matched on the normalized lexeme form so casing/stemming
-- variants are all caught.
stop_phrase(pq_text) as (
    select phraseto_tsquery('english', p)::text
    from (values
        ('moving forward'),
        ('move forward'),
        ('floor is yours'),
        ('motion to adjourn'),
        ('entertain a motion to adjourn'),
        ('will faithfully')
    ) as v(p)
),

-- Multi-word topic phrases only (>= 2 tokens), sanitized to a phrase tsquery,
-- minus the procedural stop-phrases.
topic_phrase as (
    select
        t.topic_id,
        t.name                                              as topic_name,
        t.source                                            as topic_source,
        kw.elem                                             as keyword,
        nullif(phraseto_tsquery('english', kw.elem)::text, '') as pq
    from {{ ref('civicsearch_topic') }} t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    -- CivicSearch: multi-word phrases only. Curated (issue #500): every keyword,
    -- single words included ("hyperscale") — the vocabulary is hand-picked.
    where (
            t.source = 'curated'
         or array_length(regexp_split_to_array(trim(kw.elem), '\s+'), 1) >= 2
      )
      and nullif(phraseto_tsquery('english', kw.elem)::text, '')
          not in (select pq_text from stop_phrase where pq_text is not null)
),

valid_phrase as (
    select topic_id, topic_name, topic_source, keyword, pq
    from topic_phrase
    where pq is not null
),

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

doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.content_tsv,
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

{% if not full_scan %}
-- #2510: what this incremental run scans.
new_doc as (
    select d.video_id
    from doc d
    where d.created_at > (select coalesce(max(doc_created_at), '1900-01-01'::timestamp) from {{ this }})
),

changed_topic as (
    -- #2660: changed means the topic's hash differs from the one recorded at its last scan. A topic with no matches has
    -- no rows here, so the scan log, not the table, says whether it was scanned with its current phrases.
    select h.topic_id
    from topic_hash h
    where not exists (
        select 1 from {{ this.schema }}.int_transcript_keyword_topic_scan l
        where l.topic_id = h.topic_id::text and l.topic_keyword_hash = h.topic_keyword_hash
    )
      and not exists (
        select 1 from {{ this }} t
        where t.topic_id = h.topic_id and t.topic_keyword_hash = h.topic_keyword_hash
    )
),
{% endif %}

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

-- One row per (video, topic, phrase) that hit; count DISTINCT phrases per pair.
phrase_hit as (
    select
        d.video_id,
        vp.topic_id,
        vp.topic_name,
        vp.topic_source,
        vp.keyword
    from doc d
    join valid_phrase vp
        on d.content_tsv @@ vp.pq::tsquery
    {% if not full_scan %}
    -- #2660: two legs, not one OR'd join, so each is planned on its own: new transcripts against every phrase, then
    -- the older transcripts against only the changed topics' phrases.
    where d.video_id in (select video_id from new_doc)

    union all

    select
        d.video_id,
        vp.topic_id,
        vp.topic_name,
        vp.topic_source,
        vp.keyword
    from doc d
    join valid_phrase vp
        on d.content_tsv @@ vp.pq::tsquery
    where vp.topic_id::text in (select topic_id::text from changed_topic)
      and d.video_id not in (select video_id from new_doc)
    {% endif %}
),

scored as (
    select
        video_id,
        topic_id,
        max(topic_name)             as topic_name,
        max(topic_source)           as topic_source,
        count(distinct keyword)     as n_phrase_hits
    from phrase_hit
    group by video_id, topic_id
)

select distinct
    s.video_id::text            as video_id,
    s.topic_id::text            as topic_id,
    s.topic_name::text          as topic_name,
    tp.state_code::text         as state_code,
    tp.jurisdiction_name::text  as jurisdiction_name,
    s.n_phrase_hits::integer    as n_phrase_hits,
    th.topic_keyword_hash::text as topic_keyword_hash,
    dd.created_at::timestamp    as doc_created_at,
    '{{ run_started_at }}'::timestamptz as _scanned_at
from scored s
join transcript_place tp
    on tp.video_id = s.video_id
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
