-- Alerts on the website (#4295): which alerts a reader has seen, and "Only on this website" as a choice.
--
-- Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Alerts on the website"). On the API database:
--   alert_match.read_at               when the reader opened the alerts page with this match on it; NULL while it is new.
--   user_email_pref.alert_frequency   also takes 'site': the topic's alerts show on the website and no email carries them.
--   email_subscription_daily_count    a topic alert a reader keeps on the website only isn't counted as email.
--
-- The constraint name matches api/models.py, so Base.metadata.create_all and this file build the same table.
--
-- Safe to run more than once. Needs 120 (alert_match, user_email_pref). Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/133_site_alerts.sql
-- Applying it to production is the owner's call. Undo: drop the column; set 'site' rows to 'weekly', then put the old
-- CHECK back.

BEGIN;

ALTER TABLE public.alert_match ADD COLUMN IF NOT EXISTS read_at timestamptz;
COMMENT ON COLUMN public.alert_match.read_at IS
    'When the reader saw this match on the alerts page (#4295); NULL while it is new to them.';

ALTER TABLE public.user_email_pref DROP CONSTRAINT IF EXISTS ck_user_email_pref_alert_frequency;
ALTER TABLE public.user_email_pref ADD CONSTRAINT ck_user_email_pref_alert_frequency
    CHECK (alert_frequency IN ('weekly', 'daily', 'site'));

CREATE OR REPLACE VIEW public.email_subscription_daily_count AS
SELECT
    CASE f.target_type WHEN 'place' THEN 'weekly_email' ELSE 'topic_alert' END::text AS kind,
    COALESCE(f.notify_changed_at AT TIME ZONE 'UTC', f.created_at)::date          AS on_date,
    COUNT(DISTINCT f.follower_id)::integer                                         AS readers
FROM public.social_follows f
LEFT JOIN public.user_email_pref p ON p.user_id = f.follower_id
WHERE f.notify
  AND f.target_type IN ('place', 'topic')
  AND p.all_off_at IS NULL
  AND NOT (f.target_type = 'topic' AND COALESCE(p.alert_frequency, 'weekly') = 'site')
  AND COALESCE(f.notify_changed_at AT TIME ZONE 'UTC', f.created_at) IS NOT NULL
GROUP BY 1, 2;

COMMIT;
