{{
    config(
        materialized='view',
        tags=['mart', 'youtube', 'events', 'jurisdictions', 'serving'],
    )
}}

/*
Serving view: bronze.bronze_event_youtube with jurisdiction/geo columns resolved.

Thin, column-superset VIEW over bronze.bronze_event_youtube. Every bronze column
passes through unchanged EXCEPT the five geo columns, which are COALESCE-overridden
with the canonical values from int_event_youtube__jurisdiction_resolved (grain: one
row per video_id) when that model resolved the row:

    jurisdiction_id, jurisdiction_name, jurisdiction_type, state_code, state

This replaces the old in-place Python UPDATE of bronze
(packages/scrapers/src/scrapers/youtube/backfill_youtube_jurisdiction_from_channels.py):
a downstream consumer reads resolved jurisdiction_ids from this view while bronze
stays raw.

Cardinality: bronze.video_id is unique and the resolved model is one row per
video_id, so the LEFT JOIN never fans out — row count == bronze row count MINUS
rows on channels positively classified as junk / non-government (see junk_channels).

Reviewed attribution (#514, #515): int_youtube__attribution_override carries
hand-reviewed jurisdictions for channels discovery filed under the wrong government
(seed youtube_channel_attribution_override). When a video has an override row it
wins over BOTH the resolved model and bronze for all six geo columns — including a
NULL jurisdiction for videos that name no government — so a re-crawl that writes
the old attribution back into bronze cannot bring it back into the served feed.

Retired place ids (#2924): bronze still stores legacy ids such as
municipality_<geoid> and county_<geoid>. jurisdictions now keys places as
{slug}_{geoid}, and a place and a school district can share a 7-digit geoid.
jurisdiction_id stays when it already names a jurisdictions row. Otherwise it
becomes the one jurisdictions row with that census type (jurisdiction_category)
and geoid, or null when that pair is not exactly one row. No column is added.
*/

with

bronze as (
    select * from {{ source('bronze', 'bronze_event_youtube') }}
),

-- ── Junk gate ────────────────────────────────────────────────────────────────
-- Channels POSITIVELY classified as junk (is_junk = TRUE) or non-government
-- (is_government = FALSE) by the ingestion-track classifier
-- (bronze_youtube_channel_classification) are excluded from the served feed.
-- This is the true chokepoint: it removes junk rows even when their bronze
-- jurisdiction_id was already populated (so they never reached the resolved
-- intermediate), and every downstream policy/trending mart that builds on this
-- view inherits the filter. Conservative: unclassified channels (no row / NULL
-- flags) are left in — we never drop a channel merely for being unscored.
junk_channels as (
    select channel_id
    from {{ ref('int_youtube_gated_channel') }}
),

resolved as (
    select
        video_id,
        jurisdiction_id,
        jurisdiction_name,
        jurisdiction_type,
        state_code,
        state
    from {{ ref('int_event_youtube__jurisdiction_resolved') }}
),

-- Live governments (#2924). geoid is not unique: a place and a school district
-- can share a 7-digit code. jurisdiction_category is the census type the legacy
-- id prefix used (municipality, county, township, school_district, state).
live_place as (
    select
        jurisdiction_id,
        name as jurisdiction_name,
        jurisdiction_category,
        geoid,
        state_code,
        state_name as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_id is not null
),

-- One live id per legacy prefix and geoid. A shared geoid is left unmatched.
legacy_place as (
    select
        jurisdiction_category,
        geoid,
        min(jurisdiction_id) as jurisdiction_id
    from live_place
    where geoid is not null
      and jurisdiction_category is not null
    group by jurisdiction_category, geoid
    having count(*) = 1
),

-- Hand-reviewed attribution (#514, #515): wins over resolved and bronze.
attribution as (
    select
        video_id,
        jurisdiction_id,
        jurisdiction_name,
        jurisdiction_type,
        state_code,
        state,
        city
    from {{ ref('int_youtube__attribution_override') }}
),

-- Geo columns after attribution / resolved / bronze, before the live-id repair.
sourced as (
    select
        b.id,
        b.event_id,
        b.video_id,
        b.event_date,
        b.event_time,
        b.title,
        b.description,
        b.meeting_type,
        b.location,
        b.location_description,
        b.channel_id,
        b.channel_url,
        b.channel_type,
        b.video_url,
        b.view_count,
        b.duration_minutes,
        b.like_count,
        b.language,
        b.datasource,
        b.datasource_id,
        b.published_at,
        b.loaded_at,
        b.last_updated,
        b.audio_downloaded_at,
        b.audio_file_path,
        b.audio_file_size_mb,
        b.transcript_download_at,
        b.transcript_file_path,
        b.transcript_file_size,
        b.transcript_file_error,
        b.transcript_download_attempts,
        b.policy_analysis_at,
        b.policy_analysis_error,
        b.policy_analysis_path,
        b.policy_report_at,
        b.policy_report_error,
        b.policy_report_path,
        case when a.video_id is not null then a.jurisdiction_id else
            coalesce(nullif(r.jurisdiction_id, ''), nullif(b.jurisdiction_id, ''))
        end as raw_jurisdiction_id,
        case when a.video_id is not null then a.jurisdiction_name else
            coalesce(nullif(r.jurisdiction_name, ''), nullif(b.jurisdiction_name, ''))
        end as raw_jurisdiction_name,
        case when a.video_id is not null then a.jurisdiction_type else
            coalesce(nullif(r.jurisdiction_type, ''), nullif(b.jurisdiction_type, ''))
        end as raw_jurisdiction_type,
        case when a.video_id is not null then a.city else b.city end as raw_city,
        case when a.video_id is not null then a.state_code else
            coalesce(nullif(r.state_code, ''), nullif(b.state_code, ''))
        end as raw_state_code,
        case when a.video_id is not null then a.state else
            coalesce(nullif(r.state, ''), nullif(b.state, ''))
        end as raw_state,
        a.video_id as attribution_video_id
    from bronze b
    left join resolved r on r.video_id = b.video_id
    left join attribution a on a.video_id = b.video_id
    left join junk_channels jc on jc.channel_id = nullif(trim(b.channel_id), '')
    where jc.channel_id is null
)

select
    -- Primary key
    s.id,

    -- Event identification
    s.event_id,
    s.video_id,

    -- Event details
    -- A recorded video cannot be from the future or before 1990, so an out-of-range
    -- title date (2926 for 2026, 1010 for 2010, a two-digit year read as 2029) is
    -- replaced by the upload day when plausible, or by NULL (#564, #1998).
    case
        when s.event_date > current_date + 1
            or s.event_date < date '1990-01-01'
            then case
                when s.published_at::date between date '1990-01-01' and current_date + 1
                    then s.published_at::date
            end
        else s.event_date
    end as event_date,
    s.event_time,
    s.title,
    s.description,

    -- Jurisdiction linkage — reviewed attribution wins, then the resolved value,
    -- then bronze. An attribution row with a NULL jurisdiction stays NULL.
    -- A legacy id that jurisdictions no longer has is replaced by the one live
    -- row of that census type and geoid, or null (#2924).
    coalesce(known.jurisdiction_id, legacy.jurisdiction_id) as jurisdiction_id,
    -- Display-bug repair (#501): when the effective name is NULL, equals the
    -- jurisdiction_id, or is id-shaped (`chilton_01021`, `c-AL-01021`), substitute
    -- the authoritative jurisdictions name (joined on the id this view emits).
    -- If the id isn't joinable, null the bogus name rather than surfacing the id.
    -- Real names pass through unchanged.
    case when s.attribution_video_id is not null then s.raw_jurisdiction_name else
    {{ heal_jurisdiction_name(
        's.raw_jurisdiction_name',
        's.raw_jurisdiction_id',
        'j.jurisdiction_name'
    ) }} end as jurisdiction_name,
    s.raw_jurisdiction_type as jurisdiction_type,
    s.raw_city::varchar(100) as city,
    case when s.attribution_video_id is not null then s.raw_state_code else
    coalesce(s.raw_state_code, j.state_code) end as state_code,
    case when s.attribution_video_id is not null then s.raw_state else
    coalesce(s.raw_state, j.state) end as state,

    -- Meeting details
    s.meeting_type,
    s.location,
    s.location_description,

    -- YouTube channel info
    s.channel_id,
    s.channel_url,
    s.channel_type,

    -- Video metadata
    s.video_url,
    s.view_count,
    s.duration_minutes,
    s.like_count,
    s.language,

    -- Data source tracking
    s.datasource,
    s.datasource_id,

    -- Publishing metadata
    s.published_at,

    -- Audit fields
    s.loaded_at,
    s.last_updated,

    -- Audio pipeline
    s.audio_downloaded_at,
    s.audio_file_path,
    s.audio_file_size_mb,

    -- Transcript pipeline
    s.transcript_download_at,
    s.transcript_file_path,
    s.transcript_file_size,
    s.transcript_file_error,
    s.transcript_download_attempts,

    -- Policy analysis pipeline
    s.policy_analysis_at,
    s.policy_analysis_error,
    s.policy_analysis_path,
    s.policy_report_at,
    s.policy_report_error,
    s.policy_report_path

from sourced s
left join live_place known
    on known.jurisdiction_id = s.raw_jurisdiction_id
left join legacy_place legacy
    on known.jurisdiction_id is null
   and legacy.geoid = (regexp_match(s.raw_jurisdiction_id, '_([0-9]+)$'))[1]
   and legacy.jurisdiction_category = case
        when s.raw_jurisdiction_id ~* '^municipality_' then 'municipality'
        when s.raw_jurisdiction_id ~* '^county_' then 'county'
        when s.raw_jurisdiction_id ~* '^township_' then 'township'
        when s.raw_jurisdiction_id ~* '^school_district_' then 'school_district'
        when s.raw_jurisdiction_id ~* '^state_' then 'state'
    end
left join live_place j
    on j.jurisdiction_id = coalesce(known.jurisdiction_id, legacy.jurisdiction_id)
