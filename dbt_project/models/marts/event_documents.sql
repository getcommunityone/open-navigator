-- depends_on: {{ ref('stg_openpublica__transcript') }}
-- depends_on: {{ ref('events_text_search') }}
{#
  GIN index rationale (declared in `indexes`, #938): gold carries TWO FTS GIN indexes on the body.
  * event_documents_content_tsv_idx is on the STORED content_tsv column. gold is
    the private warehouse and not size-constrained, so we keep the materialized
    vector + its index for any consumer that still ts_rank()s off content_tsv.
  * event_documents_content_fts_idx is an EXPRESSION index over
    to_tsvector('english', content). The size-constrained SERVING copy
    (publish_public_serving materialize mode) DROPS the content_tsv column to fit
    the Neon budget and matches on this expression instead; in VIEW serving mode
    the public view is over gold, so this expression index is what makes that
    view's FTS index-only (no per-row detoast) rather than a seq scan. Both modes
    therefore stay index-backed.

  The event_title pg_trgm GIN index exists for the SECOND search predicate:
  search_documents_pg / search_events_pg / count_events match `event_title ILIKE
  '%q%' OR to_tsvector('english', content) @@ q`. content is built from raw_text
  (the transcript body) ONLY, so a title-only hit must come from the ILIKE.
  Without a trigram index that leading-wildcard ILIKE is non-indexable and drags
  the WHOLE OR down to a parallel seq scan (~3.5s reading ~3.3GB over ~120k
  transcripts). The trigram index lets the planner BitmapOr the two index scans
  (~56ms), preserving title recall AND speed.
  INCREMENTAL (#1496): new and re-fetched transcripts are merged by video_id (delete+insert), so a night with a
  few thousand new transcripts no longer rewrites ~10 GB of text and three GIN indexes. Membership and metadata come
  from int_event_documents__source (a view, no text); event_documents_sync() removes rows that left it, refreshes
  changed metadata and event_id, and restores the FK to `event` if an event rebuild dropped it. A full rebuild
  (weekly, or after a change to the exclusion rules) is the safety net.
  ANALYZE runs last so the downstream link models built in the same dbt run
  (int_question_transcript_link__evidence, the keyword links) are planned with
  statistics on the fresh table rather than before autovacuum gets to it (#533).
  It costs 6 to 17 min (the expression GIN's to_tsvector over 30,000 sampled rows), so since #3666 it runs only on a
  full refresh, full_run, `--vars '{event_documents_analyze: true}'`, a first build, or when more than 10% of the rows
  changed since the last analyze (see macros/event_documents_analyze.sql). The expression index column's STATISTICS
  target is left at the default on purpose: lowering it needs the API search plans checked first.
  (This note lives in a Jinja comment, NOT inside the config() list below --
  a `--` SQL comment inside the post_hook list is not valid Jinja and breaks
  `dbt parse` for the whole project.)
#}
{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='video_id',
    on_schema_change='fail',
    tags=['marts', 'events', 'documents', 'transcripts', 'production', 'incremental'],
    indexes=(
      [
        {'columns': ['event_id'], 'type': 'btree'},
        {'columns': ['document_type'], 'type': 'btree'},
        {'columns': ['video_id'], 'type': 'btree'},
        {'columns': ['state_code'], 'type': 'btree'},
        {'columns': ['event_date'], 'type': 'btree'}
      ] + (
        [
          {'columns': ['content_tsv'], 'type': 'gin'},
          {'columns': ["to_tsvector('english', content)"], 'type': 'gin'},
          {'columns': ['event_title gin_trgm_ops'], 'type': 'gin'}
        ] if target.name != 'neon' else []
      )
    ),
    pre_hook=["{{ swap_guard() }}", "set local work_mem = '128MB'", "set local jit = off", "set local statement_timeout = '4h'"]
             + (["{{ guard_keys_snapshot('video_id') }}"] if target.name != 'neon' else []),
    post_hook=(
      ["{{ swap_guard_check() }}"]
      + (["{{ event_documents_sync() }}"] if target.name != 'neon' else [])
      + (["{{ guard_no_lost_keys('video_id', excused=guard_excused_transcripts(), snapshot=true) }}"] if target.name != 'neon' else [])
      + ([{'sql': "{{ event_documents_analyze() }}", 'transaction': false}] if target.name != 'neon' else [])
    )
  )
}}

/*
public.event_documents - searchable documents attached to a golden-record event.

One row per (event, document). Today the only document_type is 'transcript'
(video transcripts coming from events_text_search); the shape generalizes to
future agenda / minutes / caption documents without a schema change.

This model:
- Sources transcripts from events_text_search (already deduped to the best
  transcript per video and joined to event).
- Re-validates event_id against the CURRENT `event` build so the FK holds -
  event.event_id is a volatile ROW_NUMBER() surrogate (see mdm_bridge_event_*),
  so this must build after `event` (the ref() below enforces that ordering).
  The join is a LEFT JOIN and event_id is NULLABLE on purpose: ~90% of
  transcripts have no golden event yet (their video was never promoted into
  `event` - the YouTube->event promotion gap), and we keep them searchable
  rather than drop them. event_id is populated (and the API deep-links to a
  meeting) only when it resolves to a real golden event; a NULL FK value is
  valid and skips the constraint.
- Denormalizes a few event fields (title / date / jurisdiction / state) so the
  API search is a single-table scan and results carry location + a linkable
  meeting_id when an event exists.
- Backfills those denormalized fields from event_youtube_with_jurisdiction
  (one row per video_id, junk-gated, jurisdiction-resolved) for the ~90% of
  transcripts that have NO golden event yet. Without this the orphan rows came
  through with NULL title/jurisdiction/state -- searchable but rendering blank
  and silently dropped by any state/city filter in search_documents_pg. The
  golden event value still wins when it exists (COALESCE order); the YouTube
  metadata is the fallback. event_id stays NULL for orphans (no fake FK).

- Drops junk-gated and non-US (Canadian CivicSearch) transcripts; see the
  Exclusions CTEs below (#533).

Data flow:
  bronze_event_youtube_transcript -> stg_bronze_event_youtube_transcript
    -> events_text_search -> event_documents (this model)
  bronze_event_youtube -> event_youtube_with_jurisdiction --(orphan backfill)-->
  bronze_platform_meeting_caption -> stg_bronze_platform_meeting_caption
    -> event_documents (document_type 'transcript', transcript_source
       'granicus_vtt'/'granicus_srt', video_id '<platform>:<meeting_uid>'; #536)
  bronze_openpublica_transcript -> stg_openpublica__transcript (+ meeting_openpublica)
    -> event_documents (document_source 'openpublica', video_id 'openpublica:<meeting_id>'; #2284)
  bronze_internet_archive_transcript -> stg_internet_archive__transcript (+ meeting_internet_archive)
    -> event_documents (document_source 'internet_archive', video_id 'ia:<identifier>'; #5700)

Used by: api/routes/search_postgres.py (search_documents_pg).
*/

{% if is_incremental() and not var('full_run', false) %}
-- Candidates: new transcripts, and transcripts fetched again since the last build. Metadata-only changes and
-- removals are applied by the post-hooks, without touching the text.
-- #3666: the candidate ids and their source rows are fenced in MATERIALIZED CTEs, so the text compare below runs on the
-- candidates only. Inlined, the planner filtered every source row (~356k) with the md5 compare before the candidate join.
WITH cand AS MATERIALIZED (
    SELECT m.video_id
    FROM {{ ref('int_event_documents__meta') }} m
    WHERE NOT EXISTS (SELECT 1 FROM {{ this }} t WHERE t.video_id = m.video_id)
       OR m.created_at::timestamp > (SELECT coalesce(max(created_at), '1900-01-01'::timestamp) FROM {{ this }})
    -- #2726: a transcript that gained timed segments since its row was built (captions fetched for a quoted video):
    -- the row is read again so start_seconds can be cut. Small by nature: only rows whose segments just appeared.
    OR m.video_id IN (
        SELECT e.video_id
        FROM {{ ref('events_text_search') }} e
        JOIN {{ this }} t ON t.video_id = e.video_id
        WHERE e.segments IS NOT NULL AND t.segments IS NULL
    )
{%- set segments_batch = var('openpublica_segments_batch', 0) | int %}
{%- if segments_batch > 0 %}
    -- #2725: Open Publica rows built before their segments were carried hold none. Off by default (a rewrite of
    -- the rows costs about as much as a full rebuild of them, hours for ~62k): --vars '{openpublica_segments_batch: N}'
    -- reads N of them again per run, only where Open Publica gave segments. New meetings carry segments from the start.
    OR m.video_id IN (
        SELECT t.video_id
        FROM {{ this }} t
        WHERE t.document_source = 'openpublica' AND t.segments IS NULL
          AND EXISTS (SELECT 1 FROM {{ ref('stg_openpublica__transcript') }} s
                      WHERE 'openpublica:' || s.meeting_id = t.video_id AND s.segment_count > 0)
        ORDER BY t.video_id
        LIMIT {{ segments_batch }}
    )
{%- endif %}
{%- set strip_batch = var('strip_timestamps_batch', 0) | int %}
{%- if strip_batch > 0 %}
    -- #4305: rows built while LocalView's caption stamps were still in the text, N per run (off by default), once
    -- events_text_search holds the clean text.
    OR m.video_id IN (
        SELECT t.video_id
        FROM {{ this }} t
        JOIN {{ ref('events_text_search') }} e ON e.video_id = t.video_id
        WHERE t.document_source = 'localview'
          AND {{ has_inline_timestamps('t.content') }}
          AND NOT {{ has_inline_timestamps('e.raw_text') }}
        ORDER BY t.video_id
        LIMIT {{ strip_batch }}
    )
{%- endif %}
),

cand_src AS MATERIALIZED (
    SELECT *
    FROM {{ ref('int_event_documents__source') }} j
    WHERE j.video_id IN (SELECT c.video_id FROM cand c)
),

-- #2584: a candidate we already hold is rewritten only when its text changed. A re-fetch with the same text (the
-- Open Publica second pass re-stamps every transcript it re-reads) keeps its row and its created_at, so neither
-- this table nor the topic links redo it. The byte lengths are compared first: they come from the TOAST header
-- without reading the text, and a different length means different text. Only equal lengths go on to the md5.
src AS (
    SELECT *
    FROM cand_src j
    WHERE NOT EXISTS (SELECT 1 FROM {{ this }} t WHERE t.video_id = j.video_id)
       OR EXISTS (
            SELECT 1 FROM {{ this }} t
            WHERE t.video_id = j.video_id
              AND (octet_length(coalesce(t.content, '')) IS DISTINCT FROM octet_length(coalesce(j.raw_text, ''))
                   OR md5(coalesce(t.content, '')) IS DISTINCT FROM md5(coalesce(j.raw_text, ''))
                   OR (t.segments IS NULL AND j.segments IS NOT NULL))
        )
)
{% else %}
WITH src AS (
    SELECT *
    FROM {{ ref('int_event_documents__source') }} j
)
{% endif %}

SELECT
    -- Stable across builds (#1496): a 60-bit hash of video_id, so incremental rows keep their id. Rows built before
    -- #1496 keep their old ROW_NUMBER() ids until the next full rebuild; consumers only join on the id within a build.
    ('x' || substr(md5(video_id), 1, 15))::bit(60)::bigint   AS event_document_id,
    event_id,
    'transcript'::text                                     AS document_type,
    transcript_source                                      AS document_source,
    video_id,
{% if target.name == 'neon' %}
    -- Neon serving slim: full transcript text is the single largest cost on Neon
    -- (~559 MB for the national document set). On the `neon` target we DROP the
    -- full `content` and the precomputed `content_tsv` (and skip its GIN index,
    -- see the indexes config), keeping only a capped excerpt. National document full-text
    -- search is therefore disabled on Neon — search_documents_pg returns empty
    -- (content_tsv IS NULL) rather than erroring. dev keeps the full content/FTS.
    NULL::text                                             AS content,
    LEFT(raw_text, 300)                                    AS content_excerpt,
    NULL::tsvector                                         AS content_tsv,
{% else %}
    raw_text                                               AS content,
    LEFT(raw_text, 300)                                    AS content_excerpt,
    -- Precomputed full-text vector stored alongside the raw text so the search
    -- API can ts_rank() without recomputing to_tsvector over every match.
    -- Indexed by the content_tsv GIN index (see the indexes config).
    to_tsvector('english', raw_text)                       AS content_tsv,
{% endif %}
    LENGTH(raw_text)                                       AS content_length,
    CASE
        WHEN raw_text IS NOT NULL
        THEN array_length(regexp_split_to_array(TRIM(raw_text), '\s+'), 1)
        ELSE 0
    END                                                    AS word_count,
    language,
    is_auto_generated,
{% if target.name == 'neon' %}
    -- Slim segments: rebuild each cue as {"s": round(start,1), "t": text},
    -- dropping the `duration` field and long float precision to shrink the JSONB.
    CASE WHEN segments IS NULL THEN NULL ELSE (
        SELECT jsonb_agg(jsonb_build_object(
            's', round((elem->>'start')::numeric, 1),
            't', elem->>'text'
        ))
        FROM jsonb_array_elements(segments::jsonb) AS elem
    ) END                                                  AS segments,
{% else %}
    segments,
{% endif %}
    event_title,
    event_date,
    jurisdiction_name,
    jurisdiction_type,
    state_code,
    state,
    city,
    video_url,
    created_at::timestamp                                  AS created_at
FROM src
