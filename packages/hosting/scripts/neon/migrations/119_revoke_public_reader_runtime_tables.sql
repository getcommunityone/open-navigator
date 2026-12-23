-- Migration 119: public_reader cannot read API runtime tables (#3588)
--
-- Migration 112 granted SELECT on every table in public, and default privileges
-- so every later table created by this role is granted too. The API's accounts,
-- follows and claims live in public as well, so the read-only agent role could
-- read "user".email and who follows what.
--
-- This revokes SELECT on the tables defined in api/models.py, and revokes that
-- default privilege. Existing serving grants stay. A relation publish_public_serving
-- builds is granted there, one name at a time, so a new serving view is readable
-- and a new runtime table is not.
--
-- Idempotent. Apply to the local warehouse and Neon dev only; never to production
-- without the owner's explicit yes for that run.

DO $$
DECLARE
    -- Keep this list aligned with api/models.py __tablename__ values.
    runtime text[] := ARRAY[
        'user',
        'contact_oauth_state',
        'contact_submission',
        'social_follows',
        'user_locations',
        'user_lens_prefs',
        'user_signal_prefs',
        'proximity_alerts',
        'job_application_link',
        'person_claim',
        'person_profile_edit',
        -- #1064: a resident's claim, correction, hide or removal request (their own words).
        'speaker_claim',
        -- Migration 120 (#3576): email preferences, sends, alert matches, unsubscribes.
        'user_email_pref',
        'email_send',
        'alert_match',
        'email_unsubscribe_event',
        -- Migration 122 (#3783): readers' phone numbers for texts, and each day's text.
        'user_phone',
        'text_send',
        -- #3239: obituary partners (hashed API keys) and notices (private submitted text and emails).
        'obituary_partner',
        'obituary',
        -- #3243: removal requests (the requester's email and reason).
        'obituary_removal_request',
        -- #4059: ask the city: dates asked, and readers' unchecked replies.
        'city_question_ask',
        'city_question_reply',
        -- #4251: email addresses waiting for their confirmation link.
        'newsletter_signup',
        -- #4284: mistakes readers report, in their own words.
        'error_report',
        -- #4216: the block group a reader follows: roughly where they live.
        'user_neighborhood',
        -- #3912: a government's claim on its hosted community page (tied to a user).
        'community_site_claim',
        'organization_claim',
        'organization_profile_edit',
        -- #3912: a government's own links and description, written under a verified claim.
        'community_site_statement',
        -- #4768: hashed partner data-access API keys.
        'partner_api_key',
        -- #4770: partner feedback awaiting moderator triage (tied to a user).
        'partner_feedback'
    ];
    t text;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'public_reader') THEN
        RETURN;
    END IF;

    FOREACH t IN ARRAY runtime LOOP
        IF to_regclass(format('public.%I', t)) IS NOT NULL THEN
            EXECUTE format(
                'REVOKE SELECT ON TABLE public.%I FROM public_reader',
                t
            );
        END IF;
    END LOOP;

    -- Applies to the role running this migration, the same role migration 112
    -- used for the blanket default grant.
    EXECUTE
        'ALTER DEFAULT PRIVILEGES IN SCHEMA public '
        'REVOKE SELECT ON TABLES FROM public_reader';
END
$$;
