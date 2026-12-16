-- The weekly email job's retry counter (#3577).
--
-- Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Never twice"). A failed send is stored as
-- 'failed' with no address and is retried once on the next run. email_send (migration 120) holds one row per
-- (reader, kind, period) and no count of tries, so a second failure could not be told from the first and a failed
-- row would be retried on every run. attempts counts the tries for that row: 1 when it is first claimed; a retry
-- claims the row by raising it to 2 while it is still 'failed' and below the limit (core_lib.notify.weekly_email,
-- MAX_ATTEMPTS = 2). Rows from before this migration count as one try.
--
-- Safe to run more than once. Needs 120. Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/121_email_send_attempts.sql
-- Applying it to production is the owner's call; it must run before the weekly email job sends.

BEGIN;

ALTER TABLE public.email_send ADD COLUMN IF NOT EXISTS attempts smallint NOT NULL DEFAULT 1;

ALTER TABLE public.email_send DROP CONSTRAINT IF EXISTS ck_email_send_attempts;
ALTER TABLE public.email_send ADD CONSTRAINT ck_email_send_attempts CHECK (attempts >= 1);

COMMENT ON COLUMN public.email_send.attempts IS
    'Tries for this reader, kind and period: 1 when claimed, +1 per retry of a failed send (#3577).';

COMMIT;
