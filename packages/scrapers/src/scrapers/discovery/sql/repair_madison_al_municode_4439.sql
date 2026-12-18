-- #4439: Madison, Alabama's Municode portal was recorded against Madison, Missouri.
-- Moves the meeting-source row and any meetings already loaded from that portal onto
-- Madison, AL. Idempotent: re-running is a no-op once the rows already say AL.
--
-- Preview:
--   SELECT jurisdiction_id, state_code, platform, url, found_on
--   FROM bronze.bronze_jurisdiction_meeting_source
--   WHERE url ILIKE '%://madison-al.municodemeetings.com%';
--
-- Apply (local warehouse only — never Neon from an agent session):
--   psql "$OPEN_NAVIGATOR_DATABASE_URL" -v ON_ERROR_STOP=1 -f packages/scrapers/src/scrapers/discovery/sql/repair_madison_al_municode_4439.sql
--   # or: python -m scrapers.discovery.repair_madison_al_municode --apply
--
-- Run inside a single transaction (psql wraps -f; the Python CLI commits once).

CREATE TEMP TABLE _madison_al_4439 AS
SELECT j.jurisdiction_id,
       j.geoid,
       j.state_code,
       CASE
           WHEN j.jurisdiction_type IN ('city', 'town') THEN 'municipality'
           ELSE j.jurisdiction_type
       END AS jurisdiction_type
FROM public.jurisdictions j
WHERE j.state_code = 'AL'
  AND lower(j.name) = 'madison'
  AND j.jurisdiction_type IN ('city', 'town', 'municipality')
  AND COALESCE(j.is_government, true)
ORDER BY j.population DESC NULLS LAST, j.jurisdiction_id
LIMIT 1;

-- Fail loudly when Madison, AL is missing from public.jurisdictions.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM _madison_al_4439) THEN
        RAISE EXCEPTION 'repair_madison_al_municode_4439: Madison, AL not found in public.jurisdictions';
    END IF;
END $$;

-- Primary key is (jurisdiction_id, platform, url). If Madison AL already has the portal,
-- drop the wrong Missouri copy; otherwise re-key Missouri's row onto Alabama.
DELETE FROM bronze.bronze_jurisdiction_meeting_source s
USING _madison_al_4439 al
WHERE s.jurisdiction_id = 'madison_2945470'
  AND s.url ILIKE '%://madison-al.municodemeetings.com%'
  AND EXISTS (
      SELECT 1
      FROM bronze.bronze_jurisdiction_meeting_source good
      WHERE good.jurisdiction_id = al.jurisdiction_id
        AND good.url ILIKE '%://madison-al.municodemeetings.com%'
  );

UPDATE bronze.bronze_jurisdiction_meeting_source s
SET jurisdiction_id = al.jurisdiction_id,
    geoid = al.geoid,
    state_code = al.state_code,
    jurisdiction_type = al.jurisdiction_type
FROM _madison_al_4439 al
WHERE s.url ILIKE '%://madison-al.municodemeetings.com%'
  AND s.jurisdiction_id = 'madison_2945470';

-- Meetings already read from that portal.
UPDATE bronze.bronze_platform_meeting m
SET jurisdiction_id = al.jurisdiction_id,
    state_code = al.state_code
FROM _madison_al_4439 al
WHERE m.portal ILIKE 'madison-al.municodemeetings.com%'
  AND (m.jurisdiction_id IS NOT DISTINCT FROM 'madison_2945470' OR m.state_code = 'MO');
