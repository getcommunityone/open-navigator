{#
  FTS index rationale (declared in `indexes`, #938): full-text search support for search_events_pg
  (api/routes/search_postgres.py). That search UNIONs a title-FTS branch with a
  jurisdiction-substring branch; both need a GIN index or Postgres falls back to
  a 153k-row seq scan that recomputes to_tsvector per row (~3.8s for a common
  term). pg_trgm backs the leading-wildcard ILIKE on jurisdiction_name (a plain
  btree cannot). Kept as a Jinja comment, NOT a `--` SQL comment inside the
  config() list, which is invalid Jinja and breaks `dbt parse`.
#}
{{
  config(
    materialized='table',
    tags=['marts', 'events', 'production', 'cdp-compatible'],
    unique_key='event_id',
    indexes=[
      {'columns': ['event_date'], 'type': 'btree'},
      {'columns': ['event_datetime'], 'type': 'btree'},
      {'columns': ['state_code', 'state'], 'type': 'btree'},
      {'columns': ['jurisdiction_name', 'state_code'], 'type': 'btree'},
      {'columns': ['jurisdiction_id'], 'type': 'btree'},
      {'columns': ['body_name'], 'type': 'btree'},
      {'columns': ['channel_id'], 'type': 'btree'},
      {'columns': ['video_url'], 'unique': True},
      {'columns': ['source'], 'type': 'btree'},
      {'columns': ["to_tsvector('english', event_title)"], 'type': 'gin'},
      {'columns': ["jurisdiction_name gin_trgm_ops"], 'type': 'gin'}
    ]
  )
}}

/*
Production event table - API-ready meeting events

CDP-Compatible: Follows Council Data Project (CDP) backend schema
See: https://councildataproject.org/cdp-backend/database_models.html

This model:
- Unions CDP events with LocalView meetings, deduplicated by video_url
  (LocalView rows are added only when their YouTube video is not already
  present from a CDP/other source — CDP wins on conflict)
- Deduplicates within each source by video_url (keeps most recent)
- Applies quality filters
- Provides clean, consistent data for API consumption
- Maps to CDP Event and Session models

Used by: api/routes/search_postgres.py, frontend event search

MDM consolidated event: this is the single golden-record event surface in the
public schema. Per-source feeds (CDP, LocalView) live in staging/intermediate and
are unioned + deduped here. The source-occurrence crosswalk back to each
contributing row is mdm_bridge_event_source (keyed on match_key).

Data Flow:
  bronze_events_cdp -> stg_bronze_events_cdp        ┐
                                                    ├─> event (this model)
  int_events_localview_enriched (jurisdiction_id) ──┘  (anti-joined on video_url)
*/

WITH cdp_deduplicated AS (
    SELECT
        *,
        -- Rank by loaded_at to keep most recent version
        ROW_NUMBER() OVER (
            PARTITION BY
                CASE
                    WHEN video_url IS NOT NULL THEN video_url
                    ELSE CONCAT(datasource_id, '_', source)
                END
            ORDER BY loaded_at DESC, bronze_event_id DESC
        ) AS row_num
    FROM {{ ref('stg_bronze_events_cdp') }}
),

-- CDP events mapped to the shared event column set.
cdp_events AS (
    SELECT
        -- Natural dedup key, exposed for mdm_bridge_event_source to join on.
        CASE
            WHEN video_url IS NOT NULL THEN video_url
            ELSE CONCAT(datasource_id, '_', source)
        END                      AS match_key,
        title                    AS event_title,
        description              AS event_description,
        event_date,
        event_time,
        event_datetime,
        body_name,
        body_description,
        jurisdiction_id,
        channel_id,
        jurisdiction_name,
        jurisdiction_type,
        state_code,
        state,
        city,
        location,
        location_description,
        meeting_type,
        status,
        agenda_url,
        minutes_url,
        video_url,
        session_content_hash,
        view_count,
        duration_minutes,
        like_count,
        language,
        channel_type,
        channel_url,
        source,
        datasource_id,
        external_source_id
    FROM cdp_deduplicated
    WHERE
        row_num = 1
        AND NOT missing_title
        AND NOT missing_date
),

-- LocalView meetings (already keyed to a canonical jurisdiction_id) mapped to
-- the same column set. Added only when the YouTube video is not already in the
-- CDP set, so CDP remains authoritative on overlap.
localview_events AS (
    SELECT
        -- video_url is always present here (filtered below), so it is the key.
        lv.video_url                     AS match_key,
        lv.event_title,
        lv.event_description,
        lv.event_date,
        NULL::TIME                       AS event_time,
        NULL::TIMESTAMP                  AS event_datetime,
        lv.meeting_type                  AS body_name,
        NULL::TEXT                       AS body_description,
        -- #3387: a hand-reviewed YouTube attribution (int_youtube__attribution_override) wins over LocalView's place,
        -- which is the place the review moved the video away from. An override with no jurisdiction serves no place.
        CASE WHEN r.video_id IS NOT NULL THEN r.jurisdiction_id ELSE lv.jurisdiction_id END AS jurisdiction_id,
        lv.channel_id,
        CASE WHEN r.video_id IS NOT NULL THEN r.jurisdiction_name::text
             ELSE COALESCE(lv.jurisdiction_name, lv.source_place_name) END AS jurisdiction_name,
        CASE WHEN r.video_id IS NOT NULL THEN r.jurisdiction_type ELSE lv.jurisdiction_type END AS jurisdiction_type,
        CASE WHEN r.video_id IS NOT NULL THEN r.state_code::text ELSE lv.state_code END AS state_code,
        CASE WHEN r.video_id IS NOT NULL THEN r.state ELSE lv.state END AS state,
        CASE WHEN r.video_id IS NOT NULL THEN r.city::text ELSE lv.source_place_name END AS city,
        NULL::TEXT                       AS location,
        NULL::TEXT                       AS location_description,
        lv.meeting_type,
        NULL::TEXT                       AS status,
        NULL::TEXT                       AS agenda_url,
        NULL::TEXT                       AS minutes_url,
        lv.video_url,
        NULL::TEXT                       AS session_content_hash,
        lv.view_count::BIGINT            AS view_count,
        lv.duration_minutes::DOUBLE PRECISION AS duration_minutes,
        lv.like_count::BIGINT            AS like_count,
        NULL::TEXT                       AS language,
        lv.channel_type,
        NULL::TEXT                       AS channel_url,
        'localview'::TEXT                AS source,
        lv.datasource_id,
        NULL::TEXT                       AS external_source_id
    FROM {{ ref('int_events_localview_enriched') }} lv
    LEFT JOIN {{ ref('int_youtube__attribution_override') }} r ON r.video_id = lv.datasource_id
    WHERE lv.video_url IS NOT NULL
      AND NOT EXISTS (
          SELECT 1 FROM cdp_events c WHERE c.video_url = lv.video_url
      )
),

combined AS (
    SELECT * FROM cdp_events
    UNION ALL
    SELECT * FROM localview_events
)

{#
  Neon serving scope (target.name == 'neon'): restrict the golden-record event set
  to ANALYZED events only — the same predicate the API enforces
  (api/routes/search_postgres.py, EVENTS_REQUIRE_ANALYSIS=True:
   EXISTS in mdm_bridge_event_analysis). That bridge resolves an event to an
  analysis by YouTube video_id (event.video_id == event_meeting.video_id), so we
  reproduce it here from event_meeting (an upstream build-dep — no circular ref to
  the bridge, which is built AFTER this model). This drops `event` from ~153k rows
  to the ~641 analyzed events (~129 MB -> <1 MB) to fit Neon's free tier. On the
  `dev` target this CTE is absent and the FULL nationwide event set is built.
#}
{% if target.name == 'neon' %}
, analyzed_video_ids AS (
    SELECT DISTINCT NULLIF(TRIM(video_id), '') AS video_id
    FROM {{ ref('event_meeting') }}
    WHERE NULLIF(TRIM(video_id), '') IS NOT NULL
),

-- Parse the video_id out of each combined event the same way
-- mdm_bridge_event_analysis does, so the analyzed filter matches the bridge 1:1.
combined_scoped AS (
    SELECT c.*
    FROM combined c
    WHERE COALESCE(
            CASE
                WHEN c.video_url LIKE '%youtube.com%' OR c.video_url LIKE '%youtu.be%'
                THEN REGEXP_REPLACE(
                         REGEXP_REPLACE(c.video_url, '.*[?&]v=([^&]+).*', '\1'),
                         '.*youtu\.be/([^?]+).*', '\1')
            END,
            CASE
                WHEN c.source IN ('youtube', 'localview')
                THEN NULLIF(TRIM(c.datasource_id), '')
            END
          ) IN (SELECT video_id FROM analyzed_video_ids)
)
{% endif %}

SELECT
    -- Surrogate key over the unified set
    ROW_NUMBER() OVER (ORDER BY event_date DESC NULLS LAST, video_url)::BIGINT AS event_id,

    -- Natural dedup key (1:1 with event_id); join target for mdm_bridge_event_source
    match_key::TEXT                      AS match_key,

    -- Event basics (CDP-compatible)
    event_title::TEXT                    AS event_title,
    event_description::TEXT              AS event_description,
    event_date::DATE                     AS event_date,
    event_time::TIME                     AS event_time,
    event_datetime::TIMESTAMP            AS event_datetime,

    -- Meeting Body (CDP concept)
    body_name::TEXT                      AS body_name,
    body_description::TEXT               AS body_description,

    -- Organization/Jurisdiction
    jurisdiction_id::TEXT                AS jurisdiction_id,
    channel_id::TEXT                     AS channel_id,
    jurisdiction_name::TEXT              AS jurisdiction_name,
    jurisdiction_type::TEXT              AS jurisdiction_type,
    state_code::TEXT                     AS state_code,
    state::TEXT                          AS state,
    city::TEXT                           AS city,

    -- Meeting details
    location::TEXT                       AS location,
    location_description::TEXT           AS location_description,
    meeting_type::TEXT                   AS meeting_type,
    status::TEXT                         AS status,

    -- Documents/links (CDP-compatible)
    agenda_url::TEXT                     AS agenda_url,
    minutes_url::TEXT                    AS minutes_url,
    video_url::TEXT                      AS video_url,
    session_content_hash::TEXT           AS session_content_hash,

    -- YouTube video metrics
    view_count::BIGINT                   AS view_count,
    duration_minutes::DOUBLE PRECISION   AS duration_minutes,
    like_count::BIGINT                   AS like_count,
    language::TEXT                       AS language,
    channel_type::TEXT                   AS channel_type,
    channel_url::TEXT                    AS channel_url,

    -- Data source tracking (CDP-compatible)
    source::TEXT                         AS source,
    datasource_id::TEXT                  AS datasource_id,
    external_source_id::TEXT             AS external_source_id,
    CURRENT_TIMESTAMP::TIMESTAMPTZ       AS last_updated

{% if target.name == 'neon' %}
FROM combined_scoped
{% else %}
FROM combined
{% endif %}
ORDER BY event_date DESC NULLS LAST, event_id
