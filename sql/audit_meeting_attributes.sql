-- Read-only audit of blank/missing meeting header attributes across serving tables.
-- Usage:
--   psql "$DATABASE_URL" -f sql/audit_meeting_attributes.sql
--
-- Checks the attributes shown in the "Record of Proceedings" meeting header:
--   - Title
--   - Place / jurisdiction (BODY label in mockup)
--   - Governing body / board (SESSION label in mockup)
--   - Meeting date (and time where stored)
--   - Backfill opportunities via spoken_meeting_date and Jev body_type classification

\echo '=== 1. public.meeting_browse (analyzed browse cards) ==='
SELECT
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(mb.meeting_title), '') IS NULL) AS blank_title,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(mb.meeting_title), '') IS NULL) / nullif(count(*), 0), 2) AS blank_title_pct,
    count(*) FILTER (WHERE nullif(trim(mb.jurisdiction_name), '') IS NULL OR nullif(trim(mb.state_code), '') IS NULL) AS blank_place,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(mb.jurisdiction_name), '') IS NULL OR nullif(trim(mb.state_code), '') IS NULL) / nullif(count(*), 0), 2) AS blank_place_pct,
    count(*) FILTER (WHERE nullif(trim(mb.meeting_date), '') IS NULL) AS blank_date,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(mb.meeting_date), '') IS NULL) / nullif(count(*), 0), 2) AS blank_date_pct,
    count(*) FILTER (WHERE mbt.body_type IS NULL) AS blank_body_type,
    round(100.0 * count(*) FILTER (WHERE mbt.body_type IS NULL) / nullif(count(*), 0), 2) AS blank_body_type_pct
FROM public.meeting_browse mb
LEFT JOIN public.meeting_body_type mbt
    ON mbt.video_id = mb.video_id;

\echo '=== 2. public.event_meeting (AI-extracted meetings) ==='
SELECT
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) AS blank_body_name,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) / nullif(count(*), 0), 2) AS blank_body_name_pct,
    count(*) FILTER (WHERE nullif(trim(jurisdiction_name), '') IS NULL OR nullif(trim(state_code), '') IS NULL) AS blank_place,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(jurisdiction_name), '') IS NULL OR nullif(trim(state_code), '') IS NULL) / nullif(count(*), 0), 2) AS blank_place_pct,
    count(*) FILTER (WHERE nullif(trim(meeting_date), '') IS NULL) AS blank_date,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(meeting_date), '') IS NULL) / nullif(count(*), 0), 2) AS blank_date_pct,
    count(*) FILTER (WHERE nullif(trim(meeting_summary), '') IS NULL) AS blank_summary,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(meeting_summary), '') IS NULL) / nullif(count(*), 0), 2) AS blank_summary_pct
FROM public.event_meeting;

\echo '=== 3. public.meeting_body_type (recorded meetings) ==='
SELECT
    count(*) AS total_rows,
    count(*) FILTER (WHERE body_type IS NULL) AS blank_body_type,
    round(100.0 * count(*) FILTER (WHERE body_type IS NULL) / nullif(count(*), 0), 2) AS blank_body_type_pct,
    count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) AS blank_body_name,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) / nullif(count(*), 0), 2) AS blank_body_name_pct,
    count(*) FILTER (WHERE jurisdiction_id IS NULL) AS blank_jurisdiction_id,
    round(100.0 * count(*) FILTER (WHERE jurisdiction_id IS NULL) / nullif(count(*), 0), 2) AS blank_jurisdiction_id_pct,
    count(*) FILTER (WHERE meeting_date IS NULL) AS blank_date,
    round(100.0 * count(*) FILTER (WHERE meeting_date IS NULL) / nullif(count(*), 0), 2) AS blank_date_pct
FROM public.meeting_body_type;

\echo '=== 3b. public.meeting_body_type by source ==='
SELECT
    coalesce(body_source, '<null>') AS body_source,
    count(*) AS meetings,
    round(100.0 * count(*) / nullif(sum(count(*)) OVER (), 0), 2) AS pct
FROM public.meeting_body_type
GROUP BY 1
ORDER BY 2 DESC;

\echo '=== 4. public.upcoming_meeting (posted future meetings) ==='
SELECT
    source,
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) AS blank_title,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) / nullif(count(*), 0), 2) AS blank_title_pct,
    count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) AS blank_body_name,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) / nullif(count(*), 0), 2) AS blank_body_name_pct,
    count(*) FILTER (WHERE nullif(trim(meeting_time), '') IS NULL) AS blank_time,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(meeting_time), '') IS NULL) / nullif(count(*), 0), 2) AS blank_time_pct,
    count(*) FILTER (WHERE meeting_date IS NULL) AS blank_date
FROM public.upcoming_meeting
GROUP BY source
ORDER BY total_rows DESC;

\echo '=== 5. public.place_platform_meeting ==='
SELECT
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) AS blank_title,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) / nullif(count(*), 0), 2) AS blank_title_pct,
    count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) AS blank_body_name,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(body_name), '') IS NULL) / nullif(count(*), 0), 2) AS blank_body_name_pct,
    count(*) FILTER (WHERE body_type IS NULL) AS blank_body_type,
    round(100.0 * count(*) FILTER (WHERE body_type IS NULL) / nullif(count(*), 0), 2) AS blank_body_type_pct,
    count(*) FILTER (WHERE meeting_date IS NULL) AS blank_date
FROM public.place_platform_meeting;

\echo '=== 6. public.recent_transcribed_meeting & public.place_transcribed_meeting ==='
SELECT
    'recent_transcribed_meeting' AS model,
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) AS blank_title,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) / nullif(count(*), 0), 2) AS blank_title_pct,
    count(*) FILTER (WHERE jurisdiction_id IS NULL) AS blank_jurisdiction_id,
    round(100.0 * count(*) FILTER (WHERE jurisdiction_id IS NULL) / nullif(count(*), 0), 2) AS blank_jurisdiction_id_pct,
    count(*) FILTER (WHERE meeting_date IS NULL) AS blank_date
FROM public.recent_transcribed_meeting
UNION ALL
SELECT
    'place_transcribed_meeting' AS model,
    count(*) AS total_rows,
    count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) AS blank_title,
    round(100.0 * count(*) FILTER (WHERE nullif(trim(title), '') IS NULL) / nullif(count(*), 0), 2) AS blank_title_pct,
    count(*) FILTER (WHERE jurisdiction_id IS NULL) AS blank_jurisdiction_id,
    round(100.0 * count(*) FILTER (WHERE jurisdiction_id IS NULL) / nullif(count(*), 0), 2) AS blank_jurisdiction_id_pct,
    count(*) FILTER (WHERE meeting_date IS NULL) AS blank_date
FROM public.place_transcribed_meeting;

\echo '=== 7. Backfill opportunity: spoken_meeting_date for blank event_meeting dates ==='
SELECT
    count(*) AS blank_date_meetings,
    count(*) FILTER (WHERE s.spoken_meeting_date IS NOT NULL) AS has_spoken_date,
    count(*) FILTER (
        WHERE s.spoken_meeting_date IS NOT NULL
          AND s.spoken_weekday = lower(trim(to_char(s.spoken_meeting_date, 'FMDay')))
    ) AS weekday_confirmed_backfill
FROM public.event_meeting m
LEFT JOIN intermediate.int_event_meeting__spoken_date s
    ON s.video_id = m.video_id
WHERE nullif(trim(m.meeting_date), '') IS NULL;

\echo '=== 8. Backfill opportunity: Jev body_type for blank meeting_body_type rows ==='
SELECT
    count(*) AS blank_body_type_rows,
    count(*) FILTER (WHERE nullif(trim(t.transcript), '') IS NOT NULL) AS has_transcript_excerpt
FROM public.meeting_body_type mbt
LEFT JOIN (
    SELECT DISTINCT ON (video_id)
        video_id,
        transcript
    FROM bronze.bronze_event_youtube_transcript
    WHERE video_id IS NOT NULL
    ORDER BY video_id, last_updated DESC NULLS LAST
) t
    ON t.video_id = mbt.video_id
WHERE mbt.body_type IS NULL;
