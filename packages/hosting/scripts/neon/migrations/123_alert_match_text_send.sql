-- Text alerts: which text carried a topic alert match (#3783).
--
-- Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Texts"). On the API database:
--   alert_match.text_send_id   the text_send row of the text that carried this match, NULL until a text has. The
--                              text job (python -m core_lib.notify.text_alerts) sets it in the transaction that sends,
--                              so a match is texted once; email_send_id keeps doing the same for email, on its own.
--
-- Keys: a foreign key to text_send (ON DELETE SET NULL; deleting the account deletes both rows anyway). The constraint
-- name matches api/models.py, so Base.metadata.create_all and this file build the same column.
--
-- Safe to run more than once. Needs 120 (alert_match) and 122 (text_send). Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/123_alert_match_text_send.sql
-- Applying it to production is the owner's call.

BEGIN;

ALTER TABLE public.alert_match ADD COLUMN IF NOT EXISTS text_send_id bigint;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_alert_match_text_send') THEN
        ALTER TABLE public.alert_match
            ADD CONSTRAINT fk_alert_match_text_send FOREIGN KEY (text_send_id)
            REFERENCES public.text_send (text_send_id) ON DELETE SET NULL;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_alert_match_text_send ON public.alert_match (text_send_id);

COMMENT ON COLUMN public.alert_match.text_send_id IS
    'The text that carried this match (#3783); NULL until one has. Set with the send, so a match is texted once.';

COMMIT;
