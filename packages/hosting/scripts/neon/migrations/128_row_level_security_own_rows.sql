-- Migration 128: Row-level security for a reader's own rows (#4172, step 4 of #4168).
--
-- Enables Postgres Row-Level Security (RLS) on the account/settings tables in `public` and the
-- user-owned / insert-only request tables moved to `ops` by migration 127.
--
-- Safe parsing:
--   Every per-user policy uses NULLIF(current_setting('app.user_id', true), '')::int so an unset
--   setting OR an empty string after RESET evaluates to NULL and fails closed (0 rows) without
--   raising an integer cast error.
--
-- Excluded tables (no per-user owner column):
--   - public.contact_oauth_state: pre-login OAuth CSRF state tokens (no user_id).
--   - public.city_question_ask: anonymous aggregate counts (no user_id).
--
-- Do NOT use FORCE ROW LEVEL SECURITY so the table owner keeps migration/maintenance access.
--
-- Idempotent: safe to run more than once. Run after migrations 112, 126, and 127.
-- Apply to local warehouse and Neon dev only; never to production without the owner's yes.
--
-- Rollback:
--   DROP POLICY IF EXISTS own_rows ON public."user"; -- (and each table listed below)
--   DROP POLICY IF EXISTS admin_all ON public."user";
--   ALTER TABLE public."user" DISABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    spec record;
    has_public boolean;
    has_admin boolean;
    has_reader boolean;
    public_rls_tables CONSTANT text[] := ARRAY[
        'user:user_id',
        'social_follows:follower_id',
        'user_locations:user_id',
        'user_lens_prefs:user_id',
        'user_signal_prefs:user_id',
        'proximity_alerts:user_id',
        'user_email_pref:user_id',
        'user_phone:user_id',
        'email_unsubscribe_event:user_id',
        'user_neighborhood:user_id'
    ];
    ops_rls_tables CONSTANT text[] := ARRAY[
        'speaker_claim:user_id',
        'person_claim:user_id',
        'community_site_claim:user_id'
    ];
    ops_insert_only_tables CONSTANT text[] := ARRAY[
        'contact_submission',
        'obituary_removal_request'
    ];
    entry text;
    tbl text;
    col text;
BEGIN
    has_public := EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_public');
    has_admin := EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_admin');
    has_reader := EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader');

    -- 1. Account/settings tables in `public` (direct user_id / follower_id column).
    FOREACH entry IN ARRAY public_rls_tables LOOP
        tbl := split_part(entry, ':', 1);
        col := split_part(entry, ':', 2);

        IF EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relname = tbl
              AND c.relkind IN ('r', 'p')
        ) THEN
            EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);

            IF has_public THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO api_public', tbl);
                FOR spec IN
                    SELECT format('%I.%I', sn.nspname, s.relname) AS seq_fqn
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN pg_depend d ON d.refobjid = c.oid AND d.deptype IN ('a', 'i')
                    JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
                    JOIN pg_namespace sn ON sn.oid = s.relnamespace
                    WHERE n.nspname = 'public' AND c.relname = tbl
                LOOP
                    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO api_public', spec.seq_fqn);
                END LOOP;

                EXECUTE format('DROP POLICY IF EXISTS own_rows ON public.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY own_rows ON public.%I FOR ALL TO api_public '
                    'USING (%I = NULLIF(current_setting(''app.user_id'', true), '''')::int) '
                    'WITH CHECK (%I = NULLIF(current_setting(''app.user_id'', true), '''')::int)',
                    tbl, col, col
                );
            END IF;

            IF has_admin THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO api_admin', tbl);
                EXECUTE format('DROP POLICY IF EXISTS admin_all ON public.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY admin_all ON public.%I FOR ALL TO api_admin USING (true) WITH CHECK (true)',
                    tbl
                );
            END IF;
        END IF;
    END LOOP;

    -- 2. User-owned request tables in `ops` (moved by migration 127).
    FOREACH entry IN ARRAY ops_rls_tables LOOP
        tbl := split_part(entry, ':', 1);
        col := split_part(entry, ':', 2);

        IF EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'ops'
              AND c.relname = tbl
              AND c.relkind IN ('r', 'p')
        ) THEN
            EXECUTE format('ALTER TABLE ops.%I ENABLE ROW LEVEL SECURITY', tbl);
            EXECUTE format('REVOKE ALL ON ops.%I FROM PUBLIC', tbl);
            IF has_reader THEN
                EXECUTE format('REVOKE ALL ON ops.%I FROM public_reader', tbl);
            END IF;

            IF has_public THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ops.%I TO api_public', tbl);
                FOR spec IN
                    SELECT format('%I.%I', sn.nspname, s.relname) AS seq_fqn
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN pg_depend d ON d.refobjid = c.oid AND d.deptype IN ('a', 'i')
                    JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
                    JOIN pg_namespace sn ON sn.oid = s.relnamespace
                    WHERE n.nspname = 'ops' AND c.relname = tbl
                LOOP
                    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO api_public', spec.seq_fqn);
                END LOOP;

                EXECUTE format('DROP POLICY IF EXISTS own_rows ON ops.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY own_rows ON ops.%I FOR ALL TO api_public '
                    'USING (%I = NULLIF(current_setting(''app.user_id'', true), '''')::int) '
                    'WITH CHECK (%I = NULLIF(current_setting(''app.user_id'', true), '''')::int)',
                    tbl, col, col
                );
            END IF;

            IF has_admin THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ops.%I TO api_admin', tbl);
                EXECUTE format('DROP POLICY IF EXISTS admin_all ON ops.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY admin_all ON ops.%I FOR ALL TO api_admin USING (true) WITH CHECK (true)',
                    tbl
                );
            END IF;
        END IF;
    END LOOP;

    -- 3. ops.person_profile_edit has no direct user_id column; scope via ops.person_claim.
    IF EXISTS (
        SELECT 1
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'ops'
          AND c.relname = 'person_profile_edit'
          AND c.relkind IN ('r', 'p')
    ) AND EXISTS (
        SELECT 1
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'ops'
          AND c.relname = 'person_claim'
          AND c.relkind IN ('r', 'p')
    ) THEN
        ALTER TABLE ops.person_profile_edit ENABLE ROW LEVEL SECURITY;
        REVOKE ALL ON ops.person_profile_edit FROM PUBLIC;
        IF has_reader THEN
            REVOKE ALL ON ops.person_profile_edit FROM public_reader;
        END IF;

        IF has_public THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON ops.person_profile_edit TO api_public;
            FOR spec IN
                SELECT format('%I.%I', sn.nspname, s.relname) AS seq_fqn
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN pg_depend d ON d.refobjid = c.oid AND d.deptype IN ('a', 'i')
                JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
                JOIN pg_namespace sn ON sn.oid = s.relnamespace
                WHERE n.nspname = 'ops' AND c.relname = 'person_profile_edit'
            LOOP
                EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO api_public', spec.seq_fqn);
            END LOOP;

            DROP POLICY IF EXISTS own_rows ON ops.person_profile_edit;
            CREATE POLICY own_rows ON ops.person_profile_edit
                FOR ALL TO api_public
                USING (
                    EXISTS (
                        SELECT 1
                        FROM ops.person_claim pc
                        WHERE pc.person_claim_id = person_profile_edit.person_claim_id
                          AND pc.user_id = NULLIF(current_setting('app.user_id', true), '')::int
                    )
                )
                WITH CHECK (
                    EXISTS (
                        SELECT 1
                        FROM ops.person_claim pc
                        WHERE pc.person_claim_id = person_profile_edit.person_claim_id
                          AND pc.user_id = NULLIF(current_setting('app.user_id', true), '')::int
                    )
                );
        END IF;

        IF has_admin THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON ops.person_profile_edit TO api_admin;
            DROP POLICY IF EXISTS admin_all ON ops.person_profile_edit;
            CREATE POLICY admin_all ON ops.person_profile_edit
                FOR ALL TO api_admin
                USING (true)
                WITH CHECK (true);
        END IF;
    END IF;

    -- 4. Anonymous insert-only request tables in `ops` (no user_id column).
    FOREACH tbl IN ARRAY ops_insert_only_tables LOOP
        IF EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'ops'
              AND c.relname = tbl
              AND c.relkind IN ('r', 'p')
        ) THEN
            EXECUTE format('ALTER TABLE ops.%I ENABLE ROW LEVEL SECURITY', tbl);
            EXECUTE format('REVOKE ALL ON ops.%I FROM PUBLIC', tbl);
            IF has_reader THEN
                EXECUTE format('REVOKE ALL ON ops.%I FROM public_reader', tbl);
            END IF;

            IF has_public THEN
                EXECUTE format('REVOKE ALL ON ops.%I FROM api_public', tbl);
                EXECUTE format('GRANT INSERT ON ops.%I TO api_public', tbl);
                FOR spec IN
                    SELECT format('%I.%I', sn.nspname, s.relname) AS seq_fqn
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN pg_depend d ON d.refobjid = c.oid AND d.deptype IN ('a', 'i')
                    JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
                    JOIN pg_namespace sn ON sn.oid = s.relnamespace
                    WHERE n.nspname = 'ops' AND c.relname = tbl
                LOOP
                    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO api_public', spec.seq_fqn);
                END LOOP;

                EXECUTE format('DROP POLICY IF EXISTS public_insert ON ops.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY public_insert ON ops.%I FOR INSERT TO api_public WITH CHECK (true)',
                    tbl
                );
            END IF;

            IF has_admin THEN
                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ops.%I TO api_admin', tbl);
                EXECUTE format('DROP POLICY IF EXISTS admin_all ON ops.%I', tbl);
                EXECUTE format(
                    'CREATE POLICY admin_all ON ops.%I FOR ALL TO api_admin USING (true) WITH CHECK (true)',
                    tbl
                );
            END IF;
        END IF;
    END LOOP;
END
$$;
