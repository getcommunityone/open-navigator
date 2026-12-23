-- Migration 127: move admin-only tables into `ops` and add narrow approved-action view (#4170, step 2 of #4168)
--
-- Design: web_docs/docs/development/admin-data-database-security.md.
-- Requires migration 126 (creates `ops` schema and group roles `api_public`, `api_admin`, `agile_reviewer`).
--
-- Moves the request, admin-kept, reviewer-report, published-after-review, newsletter-signup and send-log
-- tables from `public` to `ops` (idempotent: skips any table already moved or not yet created).
-- Creates `ops.speaker_claim_approved_action (public_comment_id, action)` so public quote serving never
-- needs direct SELECT on `ops.speaker_claim`.
--
-- Grants:
--   PUBLIC / public_reader : nothing on `ops` tables or views.
--   api_public             : SELECT on `ops.speaker_claim_approved_action` only; no direct table access.
--   api_admin              : inherits SELECT/INSERT/UPDATE/DELETE on `ops` tables (migration 126).
--
-- Apply to local warehouse and Neon dev only after updating the API/jobs to read `ops.*`; never to
-- production without the owner's yes.
--
-- Rollback: ALTER TABLE ops.<name> SET SCHEMA public; DROP VIEW IF EXISTS ops.speaker_claim_approved_action;

DO $$
DECLARE
    tbl text;
    tables text[] := ARRAY[
        -- Requests a person files and an admin decides
        'speaker_claim',
        'person_claim',
        'person_profile_edit',
        'community_site_claim',
        'obituary_removal_request',
        'contact_submission',
        -- Admin-kept records
        'job_application_link',
        'obituary_partner',
        -- Reports only a reviewer reads
        'error_report',
        -- Submissions published after review
        'obituary',
        'city_question_reply',
        'community_site_statement',
        -- Pending email-only sign-ups
        'newsletter_signup',
        -- Send logs written by jobs
        'email_send',
        'text_send',
        'alert_match'
    ];
BEGIN
    FOREACH tbl IN ARRAY tables LOOP
        IF EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relname = tbl
              AND c.relkind IN ('r', 'p')
        ) AND NOT EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'ops'
              AND c.relname = tbl
              AND c.relkind IN ('r', 'p')
        ) THEN
            EXECUTE format('ALTER TABLE public.%I SET SCHEMA ops', tbl);
        END IF;
    END LOOP;
END
$$;

-- Narrow serving view: one row per public_comment_id with an approved hide or remove request.
-- `remove` wins over `hide` when both exist. Contains no user_id, typed text, or reviewer fields.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'ops'
          AND c.relname = 'speaker_claim'
          AND c.relkind IN ('r', 'p')
    ) THEN
        EXECUTE $view$
            CREATE OR REPLACE VIEW ops.speaker_claim_approved_action AS
            SELECT
                public_comment_id,
                CASE
                    WHEN bool_or(requested_action = 'remove') THEN 'remove'
                    ELSE 'hide'
                END AS action
            FROM ops.speaker_claim
            WHERE status = 'approved'
              AND requested_action IN ('hide', 'remove')
              AND public_comment_id IS NOT NULL
            GROUP BY public_comment_id
        $view$;

        COMMENT ON VIEW ops.speaker_claim_approved_action IS
            'One row per public_comment_id with an approved hide or remove request (remove wins). Serving reads this view instead of ops.speaker_claim (#4170).';

        REVOKE ALL ON ops.speaker_claim_approved_action FROM PUBLIC;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
            REVOKE ALL ON ops.speaker_claim_approved_action FROM public_reader;
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_public') THEN
            GRANT SELECT ON ops.speaker_claim_approved_action TO api_public;
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_admin') THEN
            GRANT SELECT ON ops.speaker_claim_approved_action TO api_admin;
        END IF;
    END IF;
END
$$;

-- Re-assert table privileges on moved tables: nothing for PUBLIC, public_reader, or api_public;
-- full DML for api_admin.
REVOKE ALL ON ALL TABLES IN SCHEMA ops FROM PUBLIC;
DO $$
DECLARE
    r text;
    tbl record;
BEGIN
    FOREACH r IN ARRAY ARRAY['public_reader', 'api_public'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            FOR tbl IN
                SELECT c.relname
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'ops'
                  AND c.relkind IN ('r', 'p')
            LOOP
                EXECUTE format('REVOKE ALL ON ops.%I FROM %I', tbl.relname, r);
            END LOOP;
        END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_admin') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ops TO api_admin;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ops TO api_admin;
    END IF;
END
$$;
