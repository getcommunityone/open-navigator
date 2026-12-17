-- Let a hide or remove name a self-introduction (#1281).
--
-- speaker_claim.comment_source gains passage_speaker. public_comment_id then holds a
-- meeting_passage_speaker_id or a meeting_speaker_intro_id. The API clears that name while the
-- request is pending or approved. Comment sources are unchanged.
--
-- Safe to run more than once. Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/126_speaker_claim_passage_speaker.sql
-- Applying it to production is the owner's call.

BEGIN;

ALTER TABLE public.speaker_claim DROP CONSTRAINT IF EXISTS ck_speaker_claim_comment_source;

ALTER TABLE public.speaker_claim
    ADD CONSTRAINT ck_speaker_claim_comment_source
    CHECK (comment_source IN ('public_comment', 'meeting_comment', 'passage_speaker'));

COMMIT;
