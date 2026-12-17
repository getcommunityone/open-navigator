-- Migration 132: a hide or remove request outlives the account that made it (#4294)
--
-- speaker_claim.user_id may be null. When a reader deletes their account, a pending or approved hide or remove keeps
-- the quote's id, the action and the status, with the account, the name and everything they typed cleared, so a hidden
-- name isn't shown again (api/account_deletion.py). The foreign key and its cascade are unchanged.
--
-- The check keeps every other request (claim, correct, feedback) tied to an account, as before.
--
-- Rollback: leave the column nullable. Rows already cleared have no account, and removing them would show those names
-- again.
--
-- Without it, DELETE /api/me answers 503 for a reader with such a request, and changes nothing.
--
-- Safe to run more than once. No row is changed or removed. Dev and local:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/132_speaker_claim_outlives_account.sql
-- Applying it to production is the owner's call.

BEGIN;

ALTER TABLE public.speaker_claim ALTER COLUMN user_id DROP NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_speaker_claim_user_or_hidden' AND conrelid = 'public.speaker_claim'::regclass
    ) THEN
        ALTER TABLE public.speaker_claim
            ADD CONSTRAINT ck_speaker_claim_user_or_hidden
            CHECK (user_id IS NOT NULL OR requested_action IN ('hide', 'remove'));
    END IF;
END
$$;

COMMIT;
