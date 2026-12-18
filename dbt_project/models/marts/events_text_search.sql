{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='video_id',
    on_schema_change='append_new_columns',
    tags=['marts', 'events', 'transcripts', 'production', 'incremental'],
    indexes=[
      {'columns': ['event_id'], 'type': 'btree'},
      {'columns': ['video_id'], 'unique': True},
      {'columns': ['transcript_source'], 'type': 'btree'}
    ],
    pre_hook=(["{{ guard_keys_snapshot('video_id') }}"] if target.name != 'neon' else []),
    post_hook=["{{ gold_pk_post_hook('video_id') }}", "{{ events_text_search_sync() }}"]
              + (["{{ guard_no_lost_keys('video_id', excused=guard_excused_transcripts(), snapshot=true) }}"] if target.name != 'neon' else [])
  )
}}
{#- #2512: an incremental run reads only bronze transcripts added or updated since the last run (that predicate
    pushes into the staging view, so the full-text checks run on those rows only). --vars '{full_run: true}' reads
    them all, without a table swap. -#}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}
{%- set strip_batch = var('strip_timestamps_batch', 0) | int -%}

/*
Production events_text_search table - Video transcripts for full-text search

This model:
- Joins transcripts to event to get event_id
- Deduplicates by video_id (keeps highest quality)
- Filters for useful transcripts (>100 chars)

Used by: int_event_documents__source (the API searches event_documents).

INCREMENTAL (#2512): delete+insert on video_id, watermarked on source_updated_at (the bronze row's
coalesce(last_updated, created_at)). events_text_search_sync() removes rows whose transcript left, turned
excluded/tombstoned or gated, or changed without being re-inserted, and re-links event_id (renumbered nightly).
The unused id (ROW_NUMBER over the whole table) is gone.

Heal (#1974): sync can delete a row while its channel is gated (or while bronze looks newer than the
copy). When the video becomes eligible again without a bronze timestamp bump, the watermark alone never
re-inserts it, and the next event_documents rebuild drops it via event_documents_sync. Incremental runs
also re-read eligible staging rows that are missing from this table, so membership catches up without a
full_run.

Data Flow:
bronze_event_youtube_transcript → stg_bronze_event_youtube_transcript → events_text_search (this model)
*/

WITH transcripts_with_quality AS (
    SELECT
        t.*,
        -- Assign quality score
        CASE
            WHEN transcript_quality = 'high' THEN 3
            WHEN transcript_quality = 'medium' THEN 2
            WHEN transcript_quality = 'low' THEN 1
            WHEN is_auto_generated = FALSE THEN 3  -- Manual transcripts are high quality
            WHEN word_count >= 500 THEN 2  -- Substantial auto-generated
            ELSE 1
        END AS quality_score,
        
        -- Rank by quality to keep best transcript per video
        ROW_NUMBER() OVER (
            PARTITION BY video_id
            ORDER BY 
                CASE
                    WHEN transcript_quality = 'high' THEN 3
                    WHEN transcript_quality = 'medium' THEN 2
                    WHEN transcript_quality = 'low' THEN 1
                    WHEN is_auto_generated = FALSE THEN 3
                    WHEN word_count >= 500 THEN 2
                    ELSE 1
                END DESC,
                created_at DESC
        ) AS quality_rank
    FROM {{ ref('stg_bronze_event_youtube_transcript') }} t
    WHERE
        NOT missing_transcript
        AND NOT very_short_transcript  -- Filter out <100 char transcripts
        {% if not full_scan %}
        AND (
            COALESCE(t.last_updated, t.created_at)
                > (SELECT COALESCE(MAX(source_updated_at), '1900-01-01'::timestamp) FROM {{ this }})
            -- #1974: restore eligible transcripts missing after a sync delete (gate lift, etc.) with no
            -- bronze timestamp bump. Without this, event_documents_sync removes them permanently.
            OR NOT EXISTS (SELECT 1 FROM {{ this }} s WHERE s.video_id = t.video_id)
            {%- if strip_batch > 0 %}
            -- #4305: rows built while caption stamps were still in the text, N per run (off by default).
            OR t.video_id IN (
                SELECT s.video_id FROM {{ this }} s
                WHERE s.transcript_source = 'localview' AND {{ has_inline_timestamps('s.raw_text') }}
                ORDER BY s.video_id
                LIMIT {{ strip_batch }}
            )
            {%- endif %}
        )
        {% endif %}
),

event_video_keys AS (
    SELECT video_id, event_id FROM {{ ref('int_event_video_keys') }}
),

transcripts_joined AS (
    SELECT
        t.bronze_transcript_id,
        -- Canonical event_id from the event mart, else the id already on bronze.
        COALESCE(e.event_id, t.event_id) AS event_id,
        t.video_id,
        t.raw_text,
        t.segments,
        t.language,
        t.is_auto_generated,
        t.transcript_source,
        t.created_at,
        COALESCE(t.last_updated, t.created_at) AS source_updated_at
    FROM transcripts_with_quality t
    LEFT JOIN event_video_keys e ON e.video_id = t.video_id
    WHERE t.quality_rank = 1  -- Keep only best transcript per video
)

SELECT
    event_id,
    video_id,
    raw_text,
    segments,
    language,
    is_auto_generated,
    transcript_source,
    created_at,
    source_updated_at
FROM transcripts_joined
-- Junk-channel gate (#1771): a transcript of a channel flagged as junk or not a government's is not searchable.
WHERE video_id IS NOT NULL
  AND video_id NOT IN (SELECT video_id FROM {{ ref('int_youtube_gated_video') }})
