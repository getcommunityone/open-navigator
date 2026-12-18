-- Migration 131: reader reports (#4284)
--
-- error_report: what a reader said is wrong with a page, a meeting summary, a transcript, a decision or a chat answer.
-- Grain: one row per distinct report still waiting; the same report sent again adds to report_count. Nothing about who
-- sent it is kept, and email addresses and phone numbers are taken out of the typed text before it is stored. Never served.
--
-- No foreign key on record_id: it is a text key into dbt-built views, which have no enforced key (as city_question_*).
-- The same table is in api/models.py (Base.metadata.create_all builds it too); this file also keeps public_reader out.
-- Design: web_docs/docs/development/reader-reports.md.
--
-- Rollback: the owner removes public.error_report; the reports in it are lost. Without the table POST /api/reports
-- answers 503 and the page tells the reader the report wasn't saved. Nothing else reads it.
--
-- Idempotent. Creates and revokes only. Dev and local:
--   psql "$NEON_DATABASE_URL_DEV" -v ON_ERROR_STOP=1 -f packages/hosting/scripts/neon/migrations/131_error_report.sql
-- Applying it to production is the owner's call.

BEGIN;

CREATE TABLE IF NOT EXISTS public.error_report (
    error_report_id      uuid        NOT NULL DEFAULT gen_random_uuid(),
    record_type          text        NOT NULL,
    record_id            text,
    kind                 text        NOT NULL,
    page_path            text        NOT NULL,
    state_code           text,
    place                text,
    note                 text,
    chat_question        text,
    chat_answer          text,
    chat_sources         jsonb,
    chat_model           text,
    chat_prompt_version  text,
    status               text        NOT NULL DEFAULT 'new',
    report_count         integer     NOT NULL DEFAULT 1,
    created_at           timestamptz NOT NULL DEFAULT now(),
    last_reported_at     timestamptz NOT NULL DEFAULT now(),
    reviewed_at          timestamptz,
    review_note          text,
    PRIMARY KEY (error_report_id),
    CONSTRAINT ck_error_report_record_type CHECK (
        record_type IN ('meeting_summary', 'transcript', 'decision', 'meeting', 'chat_answer', 'page')),
    CONSTRAINT ck_error_report_kind CHECK (
        kind IN ('wrong_fact', 'wrong_place', 'wrong_person', 'wrong_date', 'out_of_date', 'missing', 'not_in_sources',
                 'privacy', 'other')),
    CONSTRAINT ck_error_report_status CHECK (status IN ('new', 'confirmed', 'fixed', 'rejected', 'duplicate')),
    CONSTRAINT ck_error_report_count CHECK (report_count >= 1),
    CONSTRAINT ck_error_report_chat CHECK ((record_type = 'chat_answer') = (chat_answer IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_error_report_status_created ON public.error_report (status, created_at);
CREATE INDEX IF NOT EXISTS ix_error_report_record ON public.error_report (record_type, record_id);

COMMENT ON TABLE public.error_report IS
    'Mistakes readers reported (#4284), waiting for review. Holds no one''s identity. Never served.';

-- public_reader never reads this (#3588).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        REVOKE SELECT ON TABLE public.error_report FROM public_reader;
    END IF;
END
$$;

COMMIT;
