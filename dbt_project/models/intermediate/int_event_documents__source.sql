{{ config(materialized='view') }}

/*
int_event_documents__source (#1496): which transcripts belong in event_documents, and their metadata.

One row per video_id across the four legs (YouTube / CivicSearch transcripts, platform captions #536, Open Publica
#2284, archive.org #5700), with the exclusions (#533) applied. It is the membership and metadata of event_documents WITHOUT the expensive
parts (to_tsvector, the GIN indexes), so event_documents can be incremental:

  * the incremental build reads only the rows of this view that are new or changed (by created_at);
  * event_documents' post-hooks delete rows that are no longer here (junk-gated, non-US, removed) and refresh the
    metadata columns (event_id, title, date, place, video_url) that changed, from this view.

A view, so it is always current and costs nothing to build; event_documents' hooks read it without the text.
*/

with transcripts AS (
    SELECT
        event_id,
        video_id,
        raw_text,
        segments,
        language,
        is_auto_generated,
        transcript_source,
        created_at
    FROM {{ ref('events_text_search') }}
    WHERE raw_text IS NOT NULL
),

-- ── Exclusions (#533) ───────────────────────────────────────────────────────
-- Every transcript with caption text reaches this model (the staging view tests
-- the text, not the has_transcript flag). Two groups are then dropped on purpose:
--
-- 1. Junk gate. Videos on channels positively classified as junk / non-government
--    (int_youtube_gated_video → int_youtube_gated_channel). Same direct gate
--    events_text_search uses. Do NOT proxy through "absent from
--    event_youtube_with_jurisdiction": that view can exclude a real meeting for
--    other reasons (e.g. legacy jurisdiction_id join failures before #2924), and
--    the proxy then drops the transcript as if it were junk (#1974). Videos with
--    no catalog row at all are kept (unscored, never dropped — gated_video only
--    lists bronze rows on a gated channel).
junk_gated_videos AS (
    SELECT video_id
    FROM {{ ref('int_youtube_gated_video') }}
),

-- 2. Outside the US. CivicSearch also indexes Canadian municipal meetings
--    (Toronto, Ottawa, Halifax, ...). They have no US jurisdiction to resolve to
--    (the jurisdiction model is US-only), so they would show up in national search
--    and topic / question counts with no place. Identified by the CivicSearch
--    location ending in a Canadian province or territory; on 2026-11-17 these were
--    exactly the 696 CivicSearch transcripts with no resolved jurisdiction.
non_us_videos AS (
    SELECT DISTINCT c.vid_id AS video_id
    FROM {{ ref('stg_civicsearch__event') }} c
    WHERE c.location ~ '{{ canadian_location_regex() }}'
),

-- One row per video_id with junk-gated, jurisdiction-resolved metadata. Used to
-- backfill the denormalized fields for orphan transcripts (no golden event).
youtube AS (
    SELECT
        video_id,
        title              AS event_title,
        event_date,
        jurisdiction_name,
        jurisdiction_type,
        state_code,
        state,
        city,
        video_url
    FROM {{ ref('event_youtube_with_jurisdiction') }}
),

-- #2507: LocalView's own record of a meeting (title, date, place), for transcripts the YouTube catalog doesn't
-- hold. The v27 load (#2500) added ~166k LocalView meetings with no bronze_event_youtube row; without this they
-- would reach search with no state or city. One row per video (datasource_id is unique).
localview AS (
    SELECT
        datasource_id                                   AS video_id,
        NULLIF(title, '')                               AS event_title,
        event_date::date                                AS event_date,
        NULLIF(jurisdiction_name, '')                   AS jurisdiction_name,
        NULLIF(NULLIF(jurisdiction_type, ''), 'unknown') AS jurisdiction_type,
        NULLIF(state_code, '')                          AS state_code,
        NULLIF(state, '')                               AS state,
        NULLIF(city, '')                                AS city,
        NULLIF(video_url, '')                           AS video_url
    FROM {{ source('bronze', 'bronze_events_localview') }}
),

-- #3381: the hand-reviewed attribution (seed youtube_channel_attribution_override) wins over every other source,
-- the event's included. A LocalView event keeps LocalView's place, which is the place the override moved the video
-- away from; without this, 6,024 served transcripts showed it. An override with no jurisdiction serves no place.
reviewed AS (
    SELECT video_id, jurisdiction_name, jurisdiction_type, state_code, state, city
    FROM {{ ref('int_youtube__attribution_override') }}
),

-- LEFT JOIN to the current event build: validates event_id for the FK (only a
-- real golden event_id survives; otherwise NULL) and denormalizes the fields
-- search needs. Orphan transcripts (no golden event) are kept and searchable,
-- with their location/title COALESCE-backfilled from the YouTube metadata so
-- they don't render blank or get dropped by a state/city filter. The golden
-- event value wins when present; YouTube is the fallback, then LocalView (#2507).
joined AS (
    SELECT
        e.event_id,
        t.video_id,
        t.raw_text,
        t.segments,
        t.language,
        t.is_auto_generated,
        t.transcript_source,
        t.created_at,
        COALESCE(e.event_title,       y.event_title,       lv.event_title)       AS event_title,
        COALESCE(e.event_date,        y.event_date,        lv.event_date)        AS event_date,
        CASE WHEN r.video_id IS NOT NULL THEN r.jurisdiction_name
             ELSE COALESCE(e.jurisdiction_name, y.jurisdiction_name, lv.jurisdiction_name) END AS jurisdiction_name,
        CASE WHEN r.video_id IS NOT NULL THEN r.jurisdiction_type
             ELSE COALESCE(e.jurisdiction_type, y.jurisdiction_type, lv.jurisdiction_type) END AS jurisdiction_type,
        CASE WHEN r.video_id IS NOT NULL THEN r.state_code
             ELSE COALESCE(e.state_code,        y.state_code,        lv.state_code)        END AS state_code,
        CASE WHEN r.video_id IS NOT NULL THEN r.state
             ELSE COALESCE(e.state,             y.state,             lv.state)             END AS state,
        CASE WHEN r.video_id IS NOT NULL THEN r.city::text
             ELSE COALESCE(e.city,              y.city::text,        lv.city)              END AS city,
        COALESCE(e.video_url,         y.video_url,         lv.video_url)         AS video_url
    FROM transcripts t
    LEFT JOIN {{ ref('event') }} e ON e.event_id = t.event_id
    LEFT JOIN youtube y ON y.video_id = t.video_id
    LEFT JOIN localview lv ON lv.video_id = t.video_id
    LEFT JOIN reviewed r ON r.video_id = t.video_id
    WHERE NOT EXISTS (SELECT 1 FROM junk_gated_videos j WHERE j.video_id = t.video_id)
      AND NOT EXISTS (SELECT 1 FROM non_us_videos n WHERE n.video_id = t.video_id)

    UNION ALL

    -- Caption text served by a meeting platform (Granicus, #536). video_id is
    -- '<platform>:<meeting_uid>' so it can never collide with a YouTube id; there is
    -- no golden event yet, so event_id is NULL like the YouTube orphans.
    SELECT
        NULL::bigint                                        AS event_id,
        c.platform || ':' || c.meeting_uid                  AS video_id,
        c.raw_text,
        c.segments,
        c.language,
        -- Vimeo says which tracks are automatic (#5919); the other platforms don't.
        (c.caption_source = 'vimeo_vtt_auto')               AS is_auto_generated,
        c.caption_source                                    AS transcript_source,
        c.fetched_at::timestamp                             AS created_at,
        m.title                                             AS event_title,
        -- A recording can't be from after tomorrow: such a date is a mistake on the platform's page, so none is
        -- served (#5067), as for YouTube (#564). platform_meeting and upcoming_meeting keep the platform's own date.
        CASE WHEN m.meeting_date <= current_date + 1 THEN m.meeting_date END AS event_date,
        j.name::text                                        AS jurisdiction_name,
        j.jurisdiction_type                                 AS jurisdiction_type,
        m.state_code,
        m.state,
        CASE WHEN j.jurisdiction_type <> 'county' THEN j.name::text END AS city,
        m.video_url
    FROM {{ ref('stg_bronze_platform_meeting_caption') }} c
    JOIN {{ ref('stg_bronze_platform_meeting') }} m ON m.platform_meeting_id = c.platform_meeting_id
    LEFT JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = m.jurisdiction_id

    UNION ALL

    -- Open Publica transcripts (#2284). video_id is 'openpublica:<meeting_id>' so it can never collide with a
    -- YouTube id. A meeting whose YouTube recording we already transcribe, or that Open Publica's crosswalk marks as
    -- in our archive, is left out, so no meeting counts twice. video_url is the meeting's openpublica.com page: their
    -- terms ask every use to cite the meeting by title and date with a link. The timed segments (no speaker names) come
    -- through from staging (#2725) so a quote can start the recording at the quote.
    SELECT
        NULL::bigint                                        AS event_id,
        'openpublica:' || o.meeting_id                      AS video_id,
        t.transcript_text                                   AS raw_text,
        t.segments                                          AS segments,
        'en'::text                                          AS language,
        TRUE                                                AS is_auto_generated,
        'openpublica'::text                                 AS transcript_source,
        t.fetched_at::timestamp                             AS created_at,
        o.title                                             AS event_title,
        o.meeting_date                                      AS event_date,
        o.jurisdiction_name                                 AS jurisdiction_name,
        o.jurisdiction_type                                 AS jurisdiction_type,
        o.state_code,
        o.state_name                                        AS state,
        CASE WHEN o.jurisdiction_type <> 'county' THEN o.jurisdiction_name END AS city,
        o.openpublica_url                                   AS video_url
    FROM {{ ref('stg_openpublica__transcript') }} t
    JOIN {{ ref('meeting_openpublica') }} o ON o.meeting_id = t.meeting_id
    WHERE NOT coalesce(o.in_our_archive, FALSE)
      -- Plain NOT EXISTS (not wrapped in an OR) so Postgres plans one anti-join instead of rescanning the
      -- transcripts CTE per row (#3646). A NULL video_id never matches, so those rows stay, as before.
      AND NOT EXISTS (SELECT 1 FROM transcripts y WHERE y.video_id = o.video_id)

    UNION ALL

    -- archive.org recordings, from their own caption files (#5700). video_id is 'ia:<identifier>', which no YouTube id and
    -- no other leg can be. A recording that is a YouTube video whose transcript we hold is left out, so it counts once; a
    -- recording of the same meeting under another id is joined to it by its words (int_meeting_copy__youtube).
    -- int_internet_archive__meeting_title leaves out school and youth meetings (minors) and candidate events (we take no side).
    SELECT
        NULL::bigint                                        AS event_id,
        'ia:' || a.identifier                               AS video_id,
        t.transcript_text                                   AS raw_text,
        t.segments                                          AS segments,
        t.language                                          AS language,
        TRUE                                                AS is_auto_generated,
        'internet_archive'::text                            AS transcript_source,
        t.fetched_at::timestamp                             AS created_at,
        a.title                                             AS event_title,
        CASE WHEN a.meeting_date <= current_date + 1 THEN a.meeting_date END AS event_date,
        j.name::text                                        AS jurisdiction_name,
        j.jurisdiction_type                                 AS jurisdiction_type,
        j.state_code::text                                  AS state_code,
        j.state_name::text                                  AS state,
        CASE WHEN j.jurisdiction_type <> 'county' THEN j.name::text END AS city,
        a.source_url                                        AS video_url
    FROM {{ ref('stg_internet_archive__transcript') }} t
    JOIN {{ ref('meeting_internet_archive') }} a ON a.identifier = t.identifier
    JOIN {{ ref('int_internet_archive__meeting_title') }} mt ON mt.identifier = t.identifier
    JOIN {{ ref('jurisdictions') }} j ON j.jurisdiction_id = a.jurisdiction_id
    WHERE NOT EXISTS (SELECT 1 FROM transcripts y WHERE y.video_id = a.youtube_video_id)
)

select * from joined
