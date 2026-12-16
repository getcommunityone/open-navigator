-- Migration 125: ask the city (#4059, #4060)
--
-- city_question_ask: the date and number of times readers opened a question for a place. city_question_reply: the replies
-- readers sent in, unchecked, with who checked each and why. Neither holds who asked or replied. The same tables are in
-- api/models.py (create_all builds them too); this file also keeps public_reader out of them.
-- Design: web_docs/docs/development/ask-the-city.md.
--
-- Idempotent. Creates and revokes only.

BEGIN;

CREATE TABLE IF NOT EXISTS public.city_question_ask (
    jurisdiction_id  text    NOT NULL,
    topic_slug       text    NOT NULL,
    question_key     text    NOT NULL,
    last_asked_on    date    NOT NULL,
    ask_count        integer NOT NULL DEFAULT 1,
    PRIMARY KEY (jurisdiction_id, topic_slug, question_key)
);

CREATE TABLE IF NOT EXISTS public.city_question_reply (
    city_question_reply_id  uuid        NOT NULL DEFAULT gen_random_uuid(),
    jurisdiction_id         text        NOT NULL,
    topic_slug              text        NOT NULL,
    question_key            text        NOT NULL,
    reply_text              text        NOT NULL,
    source_url              text,
    replied_on              date,
    status                  text        NOT NULL DEFAULT 'pending',
    created_at              timestamptz NOT NULL DEFAULT now(),
    reviewed_by             text,
    review_reason           text,
    reviewed_at             timestamptz,
    PRIMARY KEY (city_question_reply_id),
    CONSTRAINT ck_city_question_reply_status CHECK (status IN ('pending', 'owner', 'confirmed', 'rejected'))
);
CREATE INDEX IF NOT EXISTS ix_city_question_reply_place
    ON public.city_question_reply (jurisdiction_id, topic_slug, status);

COMMENT ON TABLE public.city_question_reply IS
    'A city''s reply, sent in by a reader and not yet checked (#4059). Never served.';

-- public_reader never reads these (#3588).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        REVOKE SELECT ON TABLE public.city_question_ask, public.city_question_reply FROM public_reader;
    END IF;
END
$$;

COMMIT;
