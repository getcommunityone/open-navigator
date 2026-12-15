-- Follow places, leaders and topics in social_follows, and count follows by day (#3569).
--
-- One subscription model for the launch products (My Places, Data Stories): a signed-in reader follows a place, a
-- local leader or a topic. All three are text-keyed, so they use target_uid and the existing partial unique index
-- uq_social_follow_uid (follower_id, target_type, target_uid) keeps one row per reader and target:
--   place  -> jurisdictions.jurisdiction_id
--   leader -> person_government.person_id (the official's OCD membership id, the id /person/:id and the leader
--             search results use; never a list position)
--   topic  -> the curated topic slug (dbt_project/seeds/curated_topics.csv query_id), e.g. data-centers
--
-- This replaces the CHECK from 117 with those three added. Like 117, 'cause' stays allowed only while a cause row
-- remains (re-run 099 to convert it). It also re-applies 117's change on a database that never ran 117 (the local
-- API DB on 2026-12-14 still had 085's CHECK, with no 'tag').
--
-- public.follow_daily_count: follows by target_type and day, for counting conversions next to GA's `subscribe`
-- event. No user ids, no target ids, no emails: only a type, a date and a number. A row counts follows that still
-- exist (an unfollow deletes the row), dated by when the follow was made (created_at, stored in UTC by the API).
-- Grain: one row per (target_type, follow_date), its natural key; a view can't declare a primary key.
--
-- Safe to run more than once. Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/118_follows_place_leader_topic.sql
-- Applying it to production is the owner's call.

BEGIN;

ALTER TABLE public.social_follows DROP CONSTRAINT IF EXISTS social_follows_target_type_check;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.social_follows WHERE target_type = 'cause') THEN
        RAISE NOTICE 'social_follows still holds cause follows: keeping ''cause'' allowed; re-run 099 to convert them';
        ALTER TABLE public.social_follows ADD CONSTRAINT social_follows_target_type_check
            CHECK (target_type IN ('user', 'official', 'organization', 'tag', 'place', 'leader', 'topic', 'cause'));
    ELSE
        ALTER TABLE public.social_follows ADD CONSTRAINT social_follows_target_type_check
            CHECK (target_type IN ('user', 'official', 'organization', 'tag', 'place', 'leader', 'topic'));
    END IF;
END $$;

-- Follower counts per target (GET /api/follows/count) filter on (target_type, target_uid).
CREATE INDEX IF NOT EXISTS idx_social_follows_type_uid ON public.social_follows (target_type, target_uid)
    WHERE target_uid IS NOT NULL;

CREATE OR REPLACE VIEW public.follow_daily_count AS
SELECT
    target_type::text  AS target_type,
    created_at::date   AS follow_date,
    COUNT(*)::integer  AS follows
FROM public.social_follows
WHERE created_at IS NOT NULL
GROUP BY 1, 2;

COMMENT ON VIEW public.follow_daily_count IS
    'Follows (social_follows rows still present) by target_type and UTC day. No user ids, target ids or emails (#3569).';

COMMIT;
