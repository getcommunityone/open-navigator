-- Follow my neighborhood (#4216): the one Census block group a reader chose to save.
--
-- Rule: web_docs/docs/development/privacy-and-data-ethics.md ("Our users' data"). On the API database:
--   user_neighborhood   one row per reader who has followed a neighborhood: the 12-digit block group id and when they
--                       chose it. A block group holds about 600 to 3,000 people. Never an address, a point or a ZIP+4.
--                       "Stop following" clears both columns at once, so the row then says nothing about any place.
--
-- It is its own table, not a row of social_follows, because follows are counted in public and a block group must not be.
-- Deleting the account removes the row (the foreign key cascades). block_group_geoid is a text key into the dbt-built
-- census_block_group view, which can't carry a foreign key; the API checks it before saving.
-- The constraint names match api/models.py, so Base.metadata.create_all and this file build the same table.
--
-- Safe to run more than once. Dev and local only:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/134_user_neighborhood.sql
-- Applying it to production is the owner's call.

BEGIN;

CREATE TABLE IF NOT EXISTS public.user_neighborhood (
    user_id            integer NOT NULL,
    block_group_geoid  text,
    followed_at        timestamptz,
    PRIMARY KEY (user_id),
    CONSTRAINT fk_user_neighborhood_user FOREIGN KEY (user_id) REFERENCES public."user" (user_id) ON DELETE CASCADE,
    CONSTRAINT ck_user_neighborhood_geoid CHECK (length(block_group_geoid) = 12),
    CONSTRAINT ck_user_neighborhood_both CHECK ((block_group_geoid IS NULL) = (followed_at IS NULL))
);

COMMENT ON TABLE public.user_neighborhood IS
    'The one Census block group a reader follows (#4216); NULL once they stop. Never an address or a point, never logged, never counted in public.';

-- public_reader never reads it (#3588).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        REVOKE SELECT ON TABLE public.user_neighborhood FROM public_reader;
    END IF;
END
$$;

COMMIT;
