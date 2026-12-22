-- Migration 126: private `ops` schema and the API's group roles (#4169, step 1 of #4168)
--
-- Design: web_docs/docs/development/admin-data-database-security.md. Admin-only tables
-- (people's requests, admin-kept records, send logs) will move into `ops` in migration 127.
-- This step only makes the room and the roles; no table moves and nothing in `public` changes.
--
--   ops             schema owned by the role that runs this migration. No grant to PUBLIC or
--                   public_reader, so neither can even see a table inside it.
--   api_public      NOLOGIN group role for the public API's login. Member of public_reader (reads
--                   the serving relations). USAGE on `ops` so it can reach the narrow views
--                   migration 127 adds; no privilege on any table in `ops`.
--   api_admin       NOLOGIN group role for the admin-only API's login. Member of api_public; read,
--                   insert, update and delete on every table in `ops`, now and later (default
--                   privileges for the role that runs this migration).
--   agile_reviewer  NOLOGIN group role for agile-navigator's warehouse review tools (AN-7). Member
--                   of public_reader only; nothing on `ops`. Its review tables are granted one at a
--                   time, later.
--
-- Logins join a group and get their password outside git, e.g.:
--
--   CREATE ROLE api_public_login LOGIN PASSWORD '<from your secret store>' IN ROLE api_public;
--
-- None of the roles is a superuser, can create roles or databases, or bypasses row-level security
-- (migration 128 gives api_admin its own `USING (true)` policies). To undo, as the owner, while
-- `ops` is empty: REASSIGN OWNED and DROP OWNED for the three roles, then remove the three roles
-- and the schema.
--
-- Idempotent. Needs migration 112 first (public_reader); without it the memberships are skipped.
-- Apply to the local warehouse and Neon dev only; never to production without the owner's yes.

DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['api_public', 'api_admin', 'agile_reviewer'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format(
                'CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS',
                r
            );
        END IF;
    END LOOP;
END
$$;

CREATE SCHEMA IF NOT EXISTS ops;
COMMENT ON SCHEMA ops IS
    'Admin-only tables (#4168). No grant to PUBLIC or public_reader; api_admin reads and writes, api_public reaches only views.';

-- Nothing for PUBLIC or the read-only role, even if a later change tries to grant by default.
REVOKE ALL ON SCHEMA ops FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA ops FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA ops REVOKE ALL ON TABLES FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        REVOKE ALL ON SCHEMA ops FROM public_reader;
        REVOKE ALL ON ALL TABLES IN SCHEMA ops FROM public_reader;
        ALTER DEFAULT PRIVILEGES IN SCHEMA ops REVOKE ALL ON TABLES FROM public_reader;
    END IF;
END
$$;

-- Memberships: what each login may read in `public`.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        GRANT public_reader TO api_public;
        GRANT public_reader TO agile_reviewer;
    END IF;
END
$$;
GRANT api_public TO api_admin;

-- The public API reaches `ops` only through views added with the move (127).
GRANT USAGE ON SCHEMA ops TO api_public;

-- The admin API reads and writes every table in `ops`, including ones created later.
GRANT USAGE ON SCHEMA ops TO api_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ops TO api_admin;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ops TO api_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA ops
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO api_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA ops
    GRANT USAGE, SELECT ON SEQUENCES TO api_admin;

-- Each role may connect to this database (current_database(): local or Neon).
DO $$
BEGIN
    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO api_public, api_admin, agile_reviewer',
        current_database()
    );
END
$$;
