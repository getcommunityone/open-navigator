-- Allow 'tag' in social_follows.target_type (#1629).
--
-- Migration 085 created social_follows with
--   CHECK (target_type IN ('user', 'official', 'organization', 'cause'))
-- (Postgres named it social_follows_target_type_check). 093 moved organization
-- follows to text keys and 099 moved cause follows to the tag taxonomy
-- (target_type = 'tag'), but neither widened the CHECK. So every
-- POST /api/social/follow/tag/{tag_id} failed with a CHECK violation (500),
-- and 099's own "SET target_type = 'tag'" fails on any database that still
-- holds a cause follow.
--
-- This replaces the CHECK with the types the API writes: user, official,
-- organization, tag. 'cause' is kept only while a cause row is still there
-- (099 not applied, or rolled back): then this migration still succeeds,
-- and re-running 099 converts those rows. Safe to run more than once.
--
-- Dev only: psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/117_allow_tag_in_social_follows.sql

BEGIN;

ALTER TABLE public.social_follows DROP CONSTRAINT IF EXISTS social_follows_target_type_check;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.social_follows WHERE target_type = 'cause') THEN
        RAISE NOTICE 'social_follows still holds cause follows: keeping ''cause'' allowed; re-run 099 to convert them';
        ALTER TABLE public.social_follows ADD CONSTRAINT social_follows_target_type_check
            CHECK (target_type IN ('user', 'official', 'organization', 'tag', 'cause'));
    ELSE
        ALTER TABLE public.social_follows ADD CONSTRAINT social_follows_target_type_check
            CHECK (target_type IN ('user', 'official', 'organization', 'tag'));
    END IF;
END $$;

COMMIT;
