#!/usr/bin/env python3
"""
Copy the local ``public`` SERVING schema to a Neon ``public`` schema.

What this is
------------
The "prod deployment" database step. It mirrors the **already-built** local
``public`` serving objects (the dbt serving views over ``gold`` + the few real
serving tables) into Neon's ``public`` as plain tables. It does NOT rebuild
anything with dbt on Neon — the ``gold`` upstreams the views read don't exist
there — it just ships the materialized rows. Local ``public`` is 29 views + a
handful of tables; each is copied verbatim into a real table on the target.

What it deliberately does NOT copy (CRITICAL)
---------------------------------------------
1. **Runtime / auth tables** (see :data:`RUNTIME_OWNED`). Those are written by
   the *running prod app* — the real user accounts, OAuth flow state, social
   graph, feed prefs, and the on-demand meeting-gap cache live in the TARGET,
   not here. Copying our (usually empty local) copies over them would wipe
   production users. They are excluded from the copy and never touched.

2. **The nonprofit / 990 money + MDM graph** (see :data:`NON_SERVING`). Local
   ``public`` exposes the *entire* ``gold`` warehouse as views, including
   ``grant`` (~2.3 GB), ``mdm_organization`` (~1.7 GB), the org↔jurisdiction
   bridge (~0.8 GB) and friends — ~5 GB of "follow-the-money" / entity-resolution
   data. Neon's free tier caps the **whole project at 512 MB**, so this graph
   cannot be served from Neon at any scope; ``grant`` alone is 4.5× the cap.
   The deployment is civic-only, so we copy an explicit **allow-list** of
   civic-serving objects (:data:`CIVIC_SERVING`, ~240 MB) and skip everything
   else. Any ``public`` object that is in neither list is logged loudly and
   skipped, so a newly-added object can never silently blow the cap again.

Per-object safety
------------------
The prod API reads ``public`` while this runs, so each object is loaded into a
``<name>__load`` staging table first, then swapped in one transaction
(drop the old view/table CASCADE → rename staging into place). The "missing
table" window is just the rename txn, not the whole COPY.

Comments kept through the swap (#4205)
--------------------------------------
The swap drops the old table, and with it its ``COMMENT ON TABLE`` / ``COLUMN``.
After each swap the table and column descriptions from dbt's
``dbt_project/target/manifest.json`` are written again, so people, SQL tools and
models reading the served database can see what a field means. A missing or
unreadable manifest only warns; it never fails the publish. ``--no-comments``
skips the step.

Target
------
Defaults to **prod** (``NEON_DATABASE_URL``) because this is the prod-deploy
tool. ``--target dev`` uses ``NEON_DATABASE_URL_DEV`` for a safe rehearsal.

Usage::

    python -m hosting.neon.sync_public_to_neon                 # -> prod Neon public
    python -m hosting.neon.sync_public_to_neon --target dev     # -> dev Neon public
    python -m hosting.neon.sync_public_to_neon --dry-run        # list what would copy
    python -m hosting.neon.sync_public_to_neon --only event jurisdictions  # subset
    python -m hosting.neon.sync_public_to_neon --target lakebase --no-comments  # skip the comments step
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import socket
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

def _resolve_local_db_url() -> str:
    for var in ("LOCAL_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        val = (os.getenv(var) or "").strip()
        if val:
            return val
    raise RuntimeError(
        "No local database URL configured: set LOCAL_DATABASE_URL, "
        "OPEN_NAVIGATOR_DATABASE_URL, or NEON_DATABASE_URL_DEV."
    )


LOCAL_DB_URL = (
    os.getenv("LOCAL_DATABASE_URL")
    or os.getenv("OPEN_NAVIGATOR_DATABASE_URL")
    or os.getenv("NEON_DATABASE_URL_DEV")
    or ""
)

# Runtime / app-owned tables that live in public but are NOT serving data. The
# running prod app owns these in the TARGET; copying our local copies over them
# would destroy production users / OAuth state / feed prefs. NEVER mirror them.
RUNTIME_OWNED = frozenset(
    {
        "user",
        "contact_oauth_state",
        "social_follows",
        "user_lens_prefs",
        "user_locations",
        "user_signal_prefs",
        "meeting_document_gap_cache",
        # job-application links kept by admins on the prod admin screen (DC-1.3, #248)
        "job_application_link",
        # contact-form senders' names/emails, kept privately for follow-up (#448)
        "contact_submission",
        # ask the city: dates asked, and readers' unchecked replies (#4059: written by the app)
        "city_question_ask",
        "city_question_reply",
        # "Where Do You Stand?" answers, written by the running prod app; a deploy must never overwrite them (#851)
        "stance_response",
        # the story's before and after question (#915), written the same way; it was left unclassified until #1775
        "stance_choice_response",
        # claims of a person page and the edits a claimant makes (#2416: written by the running app)
        "person_claim",
        "person_profile_edit",
        # an organization's claim and the edits a claimant proposes (#4316: written by the running app)
        "organization_claim",
        "organization_profile_edit",
        # a resident's claim, correction, hide or removal request on their quoted comment (#1064)
        "speaker_claim",
        # a signed-in user's alerts for decisions near their places (#2416: written by the running app)
        "proximity_alerts",
        # email settings, sends, alert matches and unsubscribe records (#3576: written by the app and the email jobs)
        "user_email_pref",
        "email_send",
        "alert_match",
        "email_unsubscribe_event",
        # readers' phone numbers for text alerts and each day's text (#3783: written by the app and the text job)
        "user_phone",
        "text_send",
        # the neighborhood a reader follows (#4216: written by the app)
        "user_neighborhood",
        # pending email-only sign-ups for Our Town Weekly, with the reader's address (#4251: written by the app)
        "newsletter_signup",
        # mistakes readers report, in their own words (#4284: written by the app)
        "error_report",
        # obituary partners (hashed API keys) and notices, private submitted text included (#3239: written by the app)
        "obituary_partner",
        "obituary",
        # partner data-access API keys, hashed (#4768: written by the running app)
        "partner_api_key",
        # partner feedback awaiting moderator triage (#4770: tied to a user, written by the running app)
        "partner_feedback",
        # a government's claim on its hosted community page, tied to a user (#3912: written by the running app)
        "community_site_claim",
        # a government's own links and description on its page, written under a verified claim (#3912: by the app)
        "community_site_statement",
        # takedown requests for a hosted community page (#3912), and requests to remove an obituary (#3239): sent by people,
        # written by the app
        "community_site_takedown",
        "obituary_removal_request",
        # views over those personal tables (no identities in them, but they can't be restored without their tables)
        "follow_daily_count",
        "email_subscription_daily_count",
    }
)

# Civic-serving objects that ARE mirrored to Neon, but NOT by this generic
# copy — they have a dedicated loader that ships a slim/derived form. Listing
# them here keeps them off the unclassified-warning AND out of the full-view
# copy (the bug this guards against: local public.event_documents is a VIEW over
# gold carrying the FULL transcript text — ~13.7 GB — so a blunt copy busts the
# 512 MB cap). The slim path keeps ALL analyzed meetings as cues-only rows
# (excerpt + segment timings, content/content_tsv NULLed) → ~108 MB.
#   event_documents -> hosting/neon/sync_event_documents_to_neon.py
DEDICATED_LOADER = frozenset(
    {
        "event_documents",
        # the Databricks analysis queue (video_id + transcript text), staged by
        # hosting/neon/stage_transcripts_to_analyze.py; never a site table (#2416)
        "transcript_to_analyze",
    }
)

# The nonprofit / 990 money + MDM entity-resolution graph. These public objects
# are views over the FULL gold warehouse — together ~5 GB of materialized rows
# (grant ~2.3 GB, mdm_organization ~1.7 GB, mdm_bridge_org_jurisdiction ~0.8 GB,
# mdm_organization_nonprofit ~0.4 GB, nonprofit_sector_revenue). Neon's free
# tier caps the WHOLE project at 512 MB, so none of this can be served from
# Neon; grant alone is 4.5x the cap. The deployment is civic-only — these are
# never mirrored. Documented here (not just absent from CIVIC_SERVING) so the
# reason a heavy object is dropped is explicit at the skip site.
NON_SERVING = frozenset(
    {
        # Library of Congress place headings (#4756): local only until the owner chooses to publish them
        "place_loc_name",
        # Local government stories from each place's own news site, via the Internet Archive (#4916): local only
        # until the owner chooses to publish them; the API serves nothing from it where it is missing.
        "place_local_news",
        # When each place's local news sites were last read (#5673): goes with place_local_news.
        "place_local_news_check",
        # Archive.org Community Media meetings (#4889): local only until the owner chooses to publish them
        "meeting_internet_archive",
        # Places and public figures per meeting (#5463): local only until the owner chooses to publish them; they hold
        # Open Publica rows.
        "meeting_entity_mention",
        "meeting_place_tract",
        # Claude meeting reads (#3076): local only until the owner chooses to publish them
        "meeting_reading",
        "meeting_reading_side",
        "meeting_reading_turn",  # the speaker-turn transcript (#3090)
        "meeting_decision_item",  # every decided item with vote, amount, location, businesses (#3354)
        "land_use_request",  # decided zoning and land-use requests (#6019): held until the owner publishes them
        "land_use_request_argument",  # the arguments against each (#6019)
        "meeting_reading_mention",  # what each turn mentions (#3264)
        "meeting_reading_vote",
        "topic_place_reading",
        "topic_question",
        # built from those reads, so held back with them (#4337)
        "data_center_place_reading",
        "meeting_reading_side_reason",
        "topic_meeting_reading",
        "topic_place_reason",
        "topic_place_reason_person",
        "leader_question_argument",
        "topic_question_contest",
        "topic_question_reason",
        "grant",
        "mdm_organization",
        "mdm_organization_nonprofit",
        "mdm_bridge_org_jurisdiction",
        "nonprofit_sector_revenue",
        # raw OpenStates bills — 1.55M bills (~592 MB) + 5.7M sponsorships
        # (~1.18 GB), together ~3.5x the whole cap. The bill MAP is served by
        # rpt_bill_map_aggregate (allow-listed), so the raw rows aren't needed.
        "bills",
        "bill_sponsorship",
        # Civic but NOT used by the frontend (API + web_app audit 2026-06-14):
        # no live endpoint queries event / mdm_bridge_event_analysis /
        # instance_argument; jurisdiction_document's endpoint is registered but
        # the UI never calls it. Dropped from serving; listed here so they're
        # classified (not flagged "unclassified") and never re-copied.
        "event",
        "mdm_bridge_event_analysis",
        "instance_argument",
        "jurisdiction_document",
        # Uncontested (consent) items (#932): ~41k rows, ~12 MB in gold. No endpoint reads
        # them yet; move to CIVIC_SERVING (after a size check) when #933 serves them.
        "event_uncontested_item",
        # --- classified in #2416 (2026-12-07) ---
        # PostGIS's own catalog views and table: the extension makes them on every database
        "geography_columns",
        "geometry_columns",
        "spatial_ref_sys",
        # full payroll history (~47 MB); the served latest year is jurisdiction_public_payroll_latest
        "jurisdiction_public_payroll",
        # all topic-nonprofit pairs (~69 MB); the API reads topic_organization_serving and topic_organization_count
        "topic_organization",
        # the API applies the student-event title rule inline (api/student_events.py), so the mart isn't read
        "student_event_video",
        # no API route reads these yet; move them when one does
        "meeting_vote",
        "organization_event",
        "ballot_measure_data_center",
        "data_center_community_action",
        "data_center_community_action_source",
        # --- classified in #4337 (2026-12-17): no API route reads these yet ---
        "hospital_ed_time",
        "hospital",  # #2623: no API route reads it yet
        "jurisdiction_meeting_source",
        "jurisdiction_meeting_source_history",
        "organization_meeting_mention",
        # groups on one side of the license-plate camera debate (#2235): held until the story is checked against the
        # neutrality rule in AGENTS.md (#4310). /api/topics reads it, and the live site has never had it.
        "alpr_local_group",
    }
)

# Explicit allow-list of civic-serving public objects to mirror to Neon
# (~240 MB total — comfortably under the 512 MB free-tier cap). This is an
# allow-list, not a deny-list, on purpose: under a HARD project-size cap a new
# object must default to *excluded* so it can't silently blow the budget. When
# a genuinely civic object is added to public, add it here (the run warns about
# any unclassified object so it gets surfaced). The federal grants.gov
# opportunities mart (`grant_opportunity`) is civic and distinct from the 990
# `grant` money graph above; `tag` ships its node table only.
CIVIC_SERVING = frozenset(
    {
        # events & AI analysis
        "event_decision",
        "event_decision_place",
        "event_place_geocoded",
        "event_financial_item",
        "event_bill",
        "event_topic",
        "event_meeting",
        "event_meeting_type",  # #841: narrow meeting_type projection for analysed meetings (~0.6 MB)
        "event_meeting_document",
        "event_analysis_provenance",  # #798: how each analysis was made (one small row per analysis)
        # event_documents is intentionally absent — see DEDICATED_LOADER above
        # (slim cues-only, loaded by sync_event_documents_to_neon.py).
        "meeting_document",
        # people & officials
        "contact_official",
        "person_government",
        # jurisdictions
        "jurisdictions",
        "civic_jurisdiction",
        "jurisdiction_mapping_analysis",
        "jurisdiction_state_aggregate",
        "jurisdiction_minutes_publish_lag",
        # bills, grants opportunities, feed, taxonomy
        "grant_opportunity",
        # #2884: the workforce phrases /api/funding/grants matches grant_opportunity against (a small seed, one row
        # per keyword); without it the route has nothing to match on in production.
        "grants_workforce_keyword",
        # #2838: who funds job and workforce nonprofits by state (/api/funding/funders); one row per funder and state.
        "funder_topic_state",
        # #5230: how to apply to those of them that are private foundations; one row per foundation.
        "foundation_application_info",
        "business_program",  # government programs that help businesses (#2836)
        "rpt_bill_map_aggregate",
        "item_interestingness",
        "item_flags",
        "tag",
        # policy-question registry — the curated "Big questions" homepage section
        # reads the featured rows from policy_question; the detail page + related
        # endpoints read the other three (empty for curated rows, but the queries
        # still target the tables, so they must exist on Neon). Served via
        # /api/policy-question/*.
        "policy_question",
        "policy_question_relation",
        "canonical_argument",
        "question_instance",
        # reference series — annual CPI for the real-dollar / inflation toggle
        # (tiny: ~15 rows/series). Served via /api/cpi/annual.
        "cpi_annual",
        # federal assistance dollars per jurisdiction x FY x ALN (#1393), ~4 MB;
        # served via /api/benchmark. federal_award (111 MB) stays gold-only.
        "jurisdiction_federal_funding",
        # opioid settlement spending pilot, Michigan (#1396), 221 rows (~0.1 MB)
        "opioid_settlement_spending",
        # HUD CDBG (#1394): allocation per jurisdiction x FY (tiny) and the FY2019+ activity
        # summary by HUD activity group (~2 MB); cdbg_activity (~400k rows) stays gold-only.
        "cdbg_allocation",
        "cdbg_activity_summary",
        # Census ASPEP payroll, latest year, 12 core functions (#1395), ~3.7 MB; the full
        # history (jurisdiction_public_payroll, ~41 MB) stays gold-only.
        "jurisdiction_public_payroll_latest",
        # --- triaged 2026-06-14: small civic marts, ~26 MB combined ---
        # browse counts + directory (homepage / browse surfaces)
        "browse_directory_summary",
        "browse_transcript_count",
        "browse_entity_state_transcript_count",
        # /api/topics reads it for a place's counts and 503s on prod without it (#1007). ~6.7 MB.
        "browse_entity_place_transcript_count",
        # meeting-grain browse + topic/question linkage (Browse Topics/Questions)
        "meeting_browse",
        "meeting_question_link",
        "question_transcript_link",
        "civicsearch_topic",
        # curated-topic meeting tiles + their stored evidence passage (#500;
        # ~1-2 MB — Neon event_documents has no transcript content, #496)
        "topic_transcript_link",
        # curated-topic meeting minutes/agendas + their stored evidence passage (#4636, ~21 MB)
        "topic_document_link",
        # exact event_meeting_id -> jurisdiction_id / geoid lookup for /api/decision/map (#1158, <1 MB)
        "event_meeting_jurisdiction",
        "topic_money_and_talk",
        "place_money_and_talk",  # one town's budget beside its decisions (#4226), ~800 rows
        "policy_question_trend",
        # decision detail + arguments
        "decision_speakers",
        # county broaden crosswalk (search "Include surrounding county"); tiny
        # static lookup (~32k city→county rows). Required by the county_fips
        # search filter — must exist on Neon or that API leg errors.
        "jurisdiction_county_crosswalk",
        "jurisdiction_county",
        # finance / money lenses — jurisdiction_finance_category (~40 MB) is
        # required by /api/local-finance/combined and the homepage money game;
        # without it those routes 500 on Neon.
        "jurisdiction_finance",
        "jurisdiction_finance_category",
        "jurisdiction_property_tax_rate",
        "state_sales_tax_rate",
        "opportunity_atlas_mobility",
        "opportunity_atlas_mobility_national",
        # data center accountability (#236): small marts, one row per claim / site /
        # agenda / area-concern. Read by /api/data-centers/* (#387).
        "job_claim",
        "data_center_site",
        "data_center_site_timeline",  # #1348: one row per site, the "Over time" screen
        "data_center_agenda_item",
        "area_concern",
        # transcript passages that discuss data centers (#445); meeting docs trimmed in
        # publish_public_serving (#556) so Legistar agenda/minutes stay under the Neon budget
        "data_center_meeting_mention",
        # who spoke for and against a data center item, and the recorded votes (#930):
        # one row per meeting, and one per counted public comment (a short quote each)
        "data_center_meeting_position",
        "data_center_public_comment",
        "data_center_decision",
        "topic_decision",  # every topic's decisions, the topic pages' list (#6071); about 21,500 rows
        "data_center_hearing_verified",
        # question dashboard: place label, company named, nearby tracked site (#508), ~0.5 MB (#528)
        "decision_place_label",
        "event_decision_home",  # the area said in place of a home's address (#5560); about 1,300 small rows
        "decision_company_mention",
        "decision_nearby_data_center_site",
        # data center companies (MDM satellite) and projects with their companies,
        # governments, figures and matched decisions / passages (#531)
        "mdm_organization_data_center",
        # data center payroll jobs (BLS QCEW 518210) and the job sites cited with them (#1019); small
        "data_center_employment",
        "data_center_job_source",
        # Jev's reading of meetings for the data center / short-term rental questions, with passages (#1032)
        "meeting_policy_question_jev",
        # short-term rental platform companies (MDM satellite) and where they are named (#1015); small
        "mdm_organization_short_term_rental",
        "short_term_rental_company_mention",
        # the companies each topic names and where they are named (#1052); small
        "topic_company",
        "topic_company_mention",
        # grants from the foundations tied to tracked companies, 990 amounts as filed (#1073); ~0.2 MB
        "company_grant",
        # identity of the organizations company_grant links, so a grantee page loads without
        # mdm_organization (#1076). No dollar figures; those stay on company_grant.
        "organization_profile",
        # businesses the meetings and decisions name, and where (#1089); small: only named businesses
        "business",
        "business_mention",
        # office terms: who held which seat, when, and why they left (#1068); small
        "person_government_term",
        "council_member_term",  # who sat on a council, and when (#6065)
        # Jev's reading of each data center meeting: public lean, official lean, the two map flags (#1117); small
        "data_center_meeting_lean",
        # Jev's reading of each topic meeting: public / official lean and the map flags (#1126); small, one row per
        # meeting and topic
        "topic_meeting_lean",
        # Recorded meetings per place and year (#1140, #1194): the story timelines and dumbbell need it to tell a real
        # zero year from a year with no recordings; small (~1 MB, one row per jurisdiction and year)
        "recorded_meeting_year",
        # Recorded meetings per place and quarter (#1262): quarterly denominator for /api/data-centers/comment-metrics; small
        "recorded_meeting_quarter",
        # Recorded coverage per county (#1918): the county map's "no recordings from here yet"; tiny, one row per county
        "recorded_meeting_county",
        # Trending terms in meeting speech (#1399): only the served top rows per scope (~2 MB) and their evidence
        "trending_term",
        "trending_term_evidence",
        # Governing bodies (#1442, #1486): the body page. meeting_body is the latest 25 meetings per body, 7 columns
        # (~3 MB; the full 168k-row mart stays in gold, totals live in governing_body.meeting_count)
        "governing_body",
        "meeting_body",
        "body_membership",
        "body_recent_speaker",
        "body_member_speaking",
        # Meetings per topic, place and year (#1361): backs /api/topics/yoy for all 95 curated + CivicSearch topics (~10 MB)
        "topic_meeting_year",
        # Which videos are real public meetings (#1240, #1258): map cards only quote these; ~1 MB, one row per video
        "meeting_video_kind",
        # Public comments and who spoke (#1286, slimmed in #1389): /api/data-centers/comment-metrics, the speaker
        # drill and the speaker names on /api/topics/{id}/states read these. public.meeting_comment and
        # public.meeting_speaker_position are slim projections of the gold marts (see publish_public_serving);
        # meeting_speaker_turn has no reader and is not published. ~5 MB together.
        "meeting_comment",
        "meeting_speaker_position",
        "data_center_comment",
        "data_center_comment_place",
        "segmented_meeting",
        "meeting_passage_speaker",
        # Each public speaker's side and heat on a topic, read by a classifier from their own words (#1391): the
        # caption facts' "speakers' own words" counts read it; slim projection without not_sure rows (~3 MB)
        "meeting_speaker_topic_side",
        # Per-year speaker heat and the top concern per topic and scope (#1418): backs the chart-title picker; small
        "topic_heat_year",
        "topic_top_concern",
        "data_center_project",
        "data_center_project_company",
        "data_center_project_jurisdiction",
        "data_center_project_figure",
        "data_center_project_mention",
        # company-hosted community meetings from news / press releases, their
        # sources and recording candidates (#532)
        "data_center_community_event",
        "data_center_community_event_source",
        "data_center_community_event_recording",
        "data_center_community_event_passage",
        # recent transcribed-but-unanalyzed meetings for the homepage "What's New"
        # rail (#509): one small row per meeting from the last 180 days, with the
        # stored topic/question evidence passage (no transcript text, #496).
        "recent_transcribed_meeting",
        # The state bills each meeting names by number, with the verbatim excerpt (#1072, #1314): the meeting and
        # decision pages' "Bills mentioned" and the bill page's "Discussed at meetings"; ~14k rows, ~14 MB.
        "meeting_bill_link",
        # News stories that pass the screen and topic-word gates (#1834): headlines only, ~200 rows; the API
        # applies the private-name gate when it serves.
        "news_story",
        # NOTE: meeting_topic_link (60 MB) still deferred (budget headroom).
    }
)

# Served objects copied only to Lakebase (production since 2026-12-07, #2390, #2416). Every one is read by an API
# route, but together they are ~1.2 GB, more than Neon's whole 512 MB project, so the Neon targets skip them and
# keep their budget. Lakebase has no such cap.
LAKEBASE_SERVING = frozenset(
    {
        # meetings: headline per meeting (/api/meetings), OpenPublica meetings (#2199), video -> jurisdiction,
        # the topic links behind the meeting-browse topic filter, and the viral-meeting signal
        "meeting_headline",
        "meeting_openpublica",
        "meeting_video_jurisdiction",
        # a place's own meeting list (#4605): transcribed meetings from 2025 on, and meetings read from meeting
        # platforms (agenda / minutes / video links): about 39k rows (11 MB) and 335k rows (160 MB) on 2026-12-18
        "place_transcribed_meeting",
        "place_platform_meeting",
        "meeting_official_document",  # each recording's own agenda and minutes (#5714): about 58k rows
        "meeting_topic_link",
        "viral_meeting_signal",
        # topics: place pages, rankings, upcoming meetings, nonprofits, state legislation
        "public_school",  # a town's Schools tab (#4221)
        "topic_place_meeting",
        "topic_place_ranking",
        "topic_upcoming",
        "upcoming_meeting",  # a place's Coming up list: every posted meeting (#4571)
        "meeting_participation",  # in-person, parking, written-comment & broadcast links (#4934)
        "local_event",  # the Events tab and /events (#4223)
        "topic_organization_serving",
        "topic_organization_count",
        "topic_legislation_bill",
        "topic_legislation_category",
        # proposition readings (v4 topic readings, api/topic_readings.py) and their summaries
        "proposition_meeting_reading",
        "proposition_area_summary",
        "proposition_place_summary",
        # ballot measures and conferences tied to topics
        "ballot_measure_result",
        "ballot_measure_topic_link",
        "conference",
        "conference_topic_link",
        # help and services: shelters and resources (#2285, #2397), 311 / boat registration links (#2379)
        "homeless_resource",
        "continuum_of_care",  # the local homelessness contact for a place (#5239)
        "continuum_of_care_jurisdiction",
        "public_service_link",
        # resident incentives, programs and licenses for /api/money-programs (#5022)
        "resident_money_program",
        # ZIP centroids for /api/health-centers/nearby (#2375): one small row per ZCTA, ~33k rows, a few MB.
        "zip_centroid",
        # ZIP -> city, county and school district by 2020 population for /api/lookup/zip (#2927).
        "zip_jurisdiction_overlap",
        # post office names with no government of their own, for /api/lookup/community (#5825): a few thousand small rows.
        "community_place",
        # ZIP -> special districts by boundary for the same route (#2928): about 9k small rows, no polygons.
        "zip_special_district_overlap",
        # the area a reader saves to follow their neighborhood (#4216): 242k small rows, no polygons
        "census_block_group",
        # federal awards (/api/benchmark federal_opioid) and license-plate reader cameras (alpr routes)
        "federal_award",
        "alpr_camera",
        "nearby_place",
        "outdoor_place",
        # search: the words of every transcript (295k rows, 27 MB), so a typo can be corrected (#4179)
        "event_document_lexicon",
        # --- classified in #4337 (2026-12-17): read by the API since the 2026-12-07 copy, sizes measured that day ---
        # meetings: the body that held each one (/api/meetings fails without it) and which recordings are the same meeting
        "meeting_body_type",  # ~74 MB
        "meeting_source_map",  # ~89 MB
        "openpublica_meeting_vote",  # ~68 MB
        # topics: every counted meeting, outcomes, comments by place and the Open Publica summary links
        "topic_meeting",  # ~486 MB
        "topic_outcome_count",
        "topic_place_comment",
        "topic_summary_link",
        # Our Town Weekly: the editions and their items (#3576)
        "weekly_edition",  # ~61 MB
        "weekly_edition_item",  # ~1.1 GB, the largest table served
        "weekly_edition_live_item",  # the week in progress, so far (#4584): one week of lines, a few MB
        # bills, ballot measures and local laws in one list, local laws with their actions, and areas a local law covers
        "legislative_item",  # ~607 MB
        "local_legislation",
        "local_legislation_action",
        "place_law_area",
        "council_district",  # a city's council districts from its own map (#4218), a few hundred KB
        "legislative_district", "legislative_district_member",  # state and U.S. House districts and their members (#4404), under 2 MB
        # offices' own contact details (never a private person's), the town photo and special districts
        "jurisdiction_contact",
        "place_topic_contact",
        "place_photo",
        "place_nickname",  # the approved Wikidata nickname, "Around [nickname]" (#4212)
        "special_districts",
        # map layers and nearby help: care, jobs, venues, deadly crashes, data center buildings and comments
        "care_location",
        "county_health_care_access",  # county supply index (#2549)
        # decision clips and their topics for /api/reels (#5432): under 3k small rows
        "decision_clip",
        "decision_clip_topic",
        # every clip Reels plays, the topic clips with them (#5698): under 10k small rows
        "reel",
        "reel_topic",
        "reel_area",
        "reel_still",  # one small JPEG per clip on a city's own portal (#6055)
        "census_tract_zip",
        "zip_census_area",  # the named blocks on the ZIP map of /near-home (#6098)
        # votes by name for a town's Government tab (#5632)
        "meeting_roll_call_item",
        "meeting_roll_call",
        "meeting_roll_call_topic",
        "facility_care_link",
        "job_resource",
        "entertainment_location",
        "public_safety_station",
        "fatal_crash",
        "data_center_site_structure",
        "hospital_structure",
        "data_center_site_footprint",
        "data_center_openpublica_comment",
        # published survey estimates per area, and grants that help patients pay
        "survey_area_estimate",
        "survey_zcta_estimate",
        "survey_measure",
        "patient_assistance_grant",
        # the research we use or cite, for /research (#4762), a few KB
        "research_work",
        "research_author",
        "research_work_author",
        "research_work_use",
    }
)


def serving_set(target: str) -> frozenset:
    """The served objects a target receives: Lakebase gets the Neon list plus LAKEBASE_SERVING."""
    return CIVIC_SERVING | LAKEBASE_SERVING if target == "lakebase" else CIVIC_SERVING


# Lakebase production (#2390, #2412): a publish login if one is set, else the API's own login.
LAKEBASE_ENVS = ("LAKEBASE_PUBLISH_DATABASE_URL", "LAKEBASE_DATABASE_URL")
TARGET_ENVS: Dict[str, Tuple[str, ...]] = {
    "prod": ("NEON_DATABASE_URL",),
    "dev": ("NEON_DATABASE_URL_DEV",),
    "lakebase": LAKEBASE_ENVS,
}
NEON_TARGETS = frozenset({"prod", "dev"})


def _target_url(target: str) -> Optional[str]:
    if target not in TARGET_ENVS:
        raise ValueError(f"unknown target {target!r}")
    for env in TARGET_ENVS[target]:
        value = (os.getenv(env) or "").strip().strip('"')
        if value:
            return value
    return None


# --- Shrink guard (#2412) -------------------------------------------------------
#
# A rebuild on thin bronze can turn a served table into a handful of rows (the
# 2026-11-30 bronze drop; the 2026-12-05 Jev rebuild took a mart from 1,813 rows to
# 14). Before swapping, compare the staged row count with what the target serves now
# and refuse a large drop unless --allow-shrink is given.
DEFAULT_MAX_SHRINK = 0.2
SHRINK_MIN_ROWS = 100


class ShrinkRefused(RuntimeError):
    """The staged copy is much smaller than what the target serves now."""


def shrink_problem(
    old_rows: Optional[int], new_rows: int, max_shrink: float = DEFAULT_MAX_SHRINK, min_rows: int = SHRINK_MIN_ROWS
) -> Optional[str]:
    """Why a swap from ``old_rows`` to ``new_rows`` should be refused, or None when it's fine.

    New tables (``old_rows`` None) and small ones (under ``min_rows``) always pass: a drop
    there is noise, not a lost source.
    """
    if old_rows is None or old_rows < min_rows:
        return None
    if new_rows < old_rows * (1 - max_shrink):
        drop = 1 - new_rows / old_rows
        return f"{old_rows:,} -> {new_rows:,} rows ({drop:.0%} fewer; limit {max_shrink:.0%})"
    return None


def dbt_run_models(path: str) -> set:
    """Names of the models that succeeded in a dbt ``run_results.json`` (``--from-dbt-run``)."""
    import json

    with open(path) as fh:
        data = json.load(fh)
    names = set()
    for r in data.get("results") or []:
        uid = r.get("unique_id") or ""
        if uid.startswith("model.") and r.get("status") == "success":
            names.add(uid.rsplit(".", 1)[-1])
    return names


# --- Table and column comments kept through the swap (#4205) -------------------
#
# dbt holds a description for every model and column (#4185). The swap drops the
# old table and its comments, so after each swap we write them again from the dbt
# manifest. A served ``public.<name>`` is a copy of ``gold.<name>``
# (publish_public_serving), so a public model's docs win and the gold model of the
# same name is used when no public model has that name.

DEFAULT_MANIFEST = Path(__file__).resolve().parents[5] / "dbt_project" / "target" / "manifest.json"

# relation name -> (table description, {column name: description})
ModelDocs = dict[str, tuple[str, dict[str, str]]]


def load_model_docs(path: Path = DEFAULT_MANIFEST) -> ModelDocs:
    """Descriptions for the served ``public`` relations, by name, from a dbt ``manifest.json``.

    A ``public`` model's own docs come first; otherwise the ``gold`` model of the same
    name, which the served copy is made from.

    A missing or unreadable manifest warns and returns ``{}``: comments are a help to
    readers, never a reason to fail a publish.
    """
    try:
        with open(path) as fh:
            manifest = json.load(fh)
    except FileNotFoundError:
        logger.warning("⚠️  No dbt manifest at {}: table and column comments are not re-applied", path)
        return {}
    except (OSError, ValueError) as exc:
        logger.warning("⚠️  Could not read dbt manifest {} ({}): comments are not re-applied", path, exc)
        return {}
    try:
        return _docs_from_manifest(manifest)
    except (AttributeError, TypeError, KeyError) as exc:  # a manifest of an unexpected shape
        logger.warning("⚠️  dbt manifest {} has an unexpected shape ({}): comments are not re-applied", path, exc)
        return {}


def _docs_from_manifest(manifest: dict) -> ModelDocs:
    by_schema: dict[str, ModelDocs] = {"public": {}, "gold": {}}
    for node in (manifest.get("nodes") or {}).values():
        if node.get("resource_type") != "model" or node.get("schema") not in by_schema:
            continue
        name = node.get("alias") or node.get("name")
        if not name:
            continue
        columns = {}
        for key, col in (node.get("columns") or {}).items():
            desc = (col.get("description") or "").strip()
            if desc:
                columns[col.get("name") or key] = desc
        by_schema[node["schema"]][name] = ((node.get("description") or "").strip(), columns)
    return {**by_schema["gold"], **by_schema["public"]}


def quote_ident(name: str) -> str:
    """A Postgres identifier in double quotes, inner double quotes doubled."""
    return '"' + name.replace('"', '""') + '"'


def comment_statements(
    name: str, table_description: str, column_descriptions: dict[str, str], existing_columns: list[str]
) -> list[tuple[str, tuple[str]]]:
    """``(sql, params)`` pairs that set the comments on ``public.<name>``.

    Names are quoted as identifiers; each description is passed as a parameter, so
    quotes in it can't break the statement. Columns the table doesn't have, and empty
    descriptions, are left out.
    """
    rel = f"public.{quote_ident(name)}"
    stmts: list[tuple[str, tuple[str]]] = []
    if table_description:
        stmts.append((f"COMMENT ON TABLE {rel} IS %s", (table_description,)))
    have = set(existing_columns)
    lower = {c.lower(): c for c in existing_columns}
    for col, desc in column_descriptions.items():
        target = col if col in have else lower.get(col.lower())
        if desc and target:
            stmts.append((f"COMMENT ON COLUMN {rel}.{quote_ident(target)} IS %s", (desc,)))
    return stmts


def apply_comments(conn, name: str, docs: ModelDocs, existing_columns: list[str]) -> int:
    """Set ``public.<name>``'s table and column comments from ``docs`` and commit. Returns how many.

    Never raises: a failure is rolled back and logged as a warning, because the swap
    it follows has already committed and must stand.
    """
    entry = docs.get(name)
    if not entry:
        return 0
    stmts = comment_statements(name, entry[0], entry[1], existing_columns)
    if not stmts:
        return 0
    try:
        with conn.cursor() as cur:
            for stmt, params in stmts:
                cur.execute(stmt, params)
        conn.commit()
    except Exception as exc:  # noqa: BLE001 — comments must never fail the publish
        try:
            conn.rollback()
        except Exception as rb_exc:  # noqa: BLE001 — a dead connection has nothing to roll back
            logger.debug("   rollback after a failed comment: {}", rb_exc)
        logger.warning("⚠️  {} — comments not set: {}", name, exc)
        return 0
    logger.debug("   📝 {} — {} comment(s) set", name, len(stmts))
    return len(stmts)


# --- Keys and indexes kept through the swap (#2412) -----------------------------
#
# The staging table is created from column types only, and the old table is removed
# with CASCADE, which also removes foreign keys in other tables that point at it. So
# before the swap we read the target table's constraints and indexes, and after the
# rename we re-create them in the same transaction. Foreign keys come back NOT VALID:
# enforced for new rows without a full scan, so a stale one never blocks a publish.
# A primary key the new rows break fails the swap, and the old table stays.

def restore_statements(name: str, constraints: List[Tuple[str, str, str, str]], index_defs: List[str]) -> List[str]:
    """DDL that re-creates ``public.<name>``'s keys and indexes after the swap.

    ``constraints`` rows are (owner_table, constraint_name, contype, definition), where
    owner_table is the table that carries it (``public."<name>"`` for its own, another
    table for a foreign key pointing at it). Order: primary and unique keys, then plain
    indexes, then foreign keys.
    """
    first, last = [], []
    for owner, conname, contype, definition in constraints:
        stmt = f'ALTER TABLE {owner} ADD CONSTRAINT "{conname}" {definition}'
        if contype == "f":
            if not definition.rstrip().upper().endswith("NOT VALID"):
                stmt += " NOT VALID"
            last.append(stmt)
        elif contype in ("p", "u"):
            first.append(stmt)
    return first + list(index_defs) + last


_CONSTRAINTS_SQL = """
    SELECT c.conrelid::regclass::text, c.conname, c.contype, pg_get_constraintdef(c.oid)
    FROM pg_constraint c
    WHERE (c.conrelid = %(t)s::regclass AND c.contype IN ('p', 'u', 'f'))
       OR (c.confrelid = %(t)s::regclass AND c.contype = 'f' AND c.conrelid <> %(t)s::regclass)
    ORDER BY c.contype, c.conname
"""
_INDEXES_SQL = """
    SELECT pg_get_indexdef(i.indexrelid)
    FROM pg_index i
    WHERE i.indrelid = %(t)s::regclass
      AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = i.indexrelid)
    ORDER BY 1
"""


def _target_keys(cur, name: str) -> List[str]:
    t = f'public."{name}"'
    cur.execute(_CONSTRAINTS_SQL, {"t": t})
    constraints = [tuple(r) for r in cur.fetchall()]
    cur.execute(_INDEXES_SQL, {"t": t})
    index_defs = [r[0] for r in cur.fetchall()]
    return restore_statements(name, constraints, index_defs)


# --- The warehouse's keys and indexes on a served copy (#4337) -------------------
#
# `_target_keys` keeps what the target already had, so a table published for the first time
# arrived with no primary key and no index, and every request scanned it. The warehouse table
# (``gold.<name>``) has both, so after the swap the ones the target lacks are built from it.

_GOLD_PRIMARY_KEY_SQL = """
    SELECT pg_get_constraintdef(c.oid)
    FROM pg_constraint c
    WHERE c.conrelid = to_regclass(%(t)s) AND c.contype = 'p'
"""
_GOLD_INDEXES_SQL = """
    SELECT pg_get_indexdef(i.indexrelid)
    FROM pg_index i
    WHERE i.indrelid = to_regclass(%(t)s) AND i.indisvalid AND NOT i.indisprimary
    ORDER BY 1
"""
_INDEX_DEF = re.compile(r"^CREATE (?P<unique>UNIQUE )?INDEX .+? ON (?:ONLY )?\S+ (?P<body>USING .+)$", re.DOTALL)


def warehouse_key_statements(
    name: str,
    gold_primary_key: str | None,
    gold_index_defs: list[str],
    target_has_primary_key: bool,
    target_index_defs: list[str],
) -> list[str]:
    """DDL for the warehouse's primary key and indexes that ``public.<name>`` lacks on the target.

    Two indexes are the same when everything after the table name matches, whatever they are called: dbt names
    an index by a hash, or after its temporary table. The name given here comes from the definition, so it is the
    same on every publish.
    """

    def body(index_def: str) -> str | None:
        m = _INDEX_DEF.match(index_def)
        return f"{m['unique'] or ''}{m['body']}" if m else None

    table = f"public.{quote_ident(name)}"
    stmts = []
    if gold_primary_key and not target_has_primary_key:
        stmts.append(f"ALTER TABLE {table} ADD {gold_primary_key}")
    have = {body(d) for d in target_index_defs}
    for index_def in gold_index_defs:
        key = body(index_def)
        if key is None or key in have:
            continue
        have.add(key)
        unique = "UNIQUE " if key.startswith("UNIQUE ") else ""
        digest = hashlib.sha256(key.encode()).hexdigest()[:10]
        index_name = quote_ident(f"{name[:46]}_{digest}_idx")
        stmts.append(f"CREATE {unique}INDEX IF NOT EXISTS {index_name} ON {table} {key.removeprefix('UNIQUE ')}")
    return stmts


def add_warehouse_keys(local_conn, target_conn, name: str) -> int:
    """Build ``gold.<name>``'s primary key and indexes on the target's ``public.<name>``. Returns how many were built.

    Each runs in its own transaction. One that can't be built (a column the served copy leaves out, an extension the
    target doesn't have) is a warning, never a failed publish: the table is already swapped in and right.
    """
    gold = {"t": f"gold.{quote_ident(name)}"}
    with local_conn.cursor() as cur:
        cur.execute(_GOLD_PRIMARY_KEY_SQL, gold)
        row = cur.fetchone()
        cur.execute(_GOLD_INDEXES_SQL, gold)
        gold_indexes = [r[0] for r in cur.fetchall()]
    target = {"t": f"public.{quote_ident(name)}"}
    with target_conn.cursor() as cur:
        cur.execute(_GOLD_PRIMARY_KEY_SQL, target)
        has_primary_key = cur.fetchone() is not None
        cur.execute(_GOLD_INDEXES_SQL, target)
        target_indexes = [r[0] for r in cur.fetchall()]
    target_conn.commit()
    built = 0
    for ddl in warehouse_key_statements(name, row[0] if row else None, gold_indexes, has_primary_key, target_indexes):
        try:
            with target_conn.cursor() as cur:
                cur.execute(ddl)
            target_conn.commit()
            built += 1
        except psycopg2.Error as exc:
            if getattr(target_conn, "closed", 0):
                raise  # the connection is gone: main() says so and stops
            target_conn.rollback()
            logger.warning("⚠️  {} — not built: {} ({})", name, ddl, str(exc).strip().splitlines()[0])
    return built


def _same_database(url_a: str, url_b: str) -> bool:
    """True if two libpq URLs point at the same host:port/database.

    Guards against the footgun where the target resolves to the LOCAL warehouse
    (e.g. NEON_DATABASE_URL_DEV is set to localhost:5433): copying public ->
    itself would DROP the local serving views and self-deadlock the COPY read
    lock against its own DROP. We refuse rather than corrupt the source.
    """
    a, b = urlparse(url_a), urlparse(url_b)
    norm = lambda h: (h or "localhost").lower()
    return (
        norm(a.hostname) == norm(b.hostname)
        and (a.port or 5432) == (b.port or 5432)
        and (a.path or "").lstrip("/") == (b.path or "").lstrip("/")
    )


#: marker substrings of a DNS / name-resolution failure across psycopg2/libc.
_DNS_FAILURE_HINTS = (
    "could not translate host name",
    "name or service not known",
    "temporary failure in name resolution",
    "nodename nor servname provided",
)


def _vpn_dns_message(host: str, detail: str) -> str:
    """Operator-facing message for a host that won't resolve.

    The dominant cause in this dev setup is a **VPN (or split-DNS) intercepting
    name resolution** — frequently seen on WSL2 — not a dead Neon endpoint. We
    say so plainly with the fix, instead of leaking a psycopg2 traceback.
    """
    return (
        f"🌐 Cannot resolve Neon host '{host}' — {detail}\n"
        "      This is almost always a VPN / split-DNS issue intercepting name "
        "resolution (common on WSL2), NOT a Neon outage.\n"
        "      Fix: disconnect (or reconnect) the VPN, confirm with "
        f"`nslookup {host}`, then retry. Nothing on Neon was touched."
    )


def _preflight_resolves(url: str) -> Optional[str]:
    """Resolve the target host before we try to connect.

    Returns ``None`` if the host resolves, or a ready-to-log operator message if
    it does not (so the caller can fail fast and clean rather than mid-copy)."""
    parsed = urlparse(url)
    host, port = parsed.hostname, parsed.port or 5432
    if not host:
        return None
    try:
        socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        return None
    except socket.gaierror as exc:
        return _vpn_dns_message(host, str(exc))


def _is_dns_failure(exc: BaseException) -> bool:
    return any(h in str(exc).lower() for h in _DNS_FAILURE_HINTS)


def _serving_objects(local_conn, target: str = "prod") -> List[str]:
    """Civic-serving local public relations to mirror, sorted.

    Returns only objects on the :data:`CIVIC_SERVING` allow-list. Under Neon's
    hard 512 MB project cap a blunt "everything in public minus a deny-list"
    copy ships the ~5 GB nonprofit/MDM money graph and fails object-by-object;
    so we copy an explicit civic allow-list instead. Any public object that is
    classified by *neither* the allow-list nor the runtime/non-serving
    deny-lists is logged as a warning and skipped, so a newly-added object is
    surfaced for triage rather than silently busting the cap.
    """
    with local_conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.relname
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v', 'm')
            ORDER BY c.relname
            """
        )
        present = [r[0] for r in cur.fetchall()]

    unclassified = [
        r
        for r in present
        if r not in CIVIC_SERVING
        and r not in LAKEBASE_SERVING
        and r not in RUNTIME_OWNED
        and r not in NON_SERVING
        and r not in DEDICATED_LOADER
    ]
    if unclassified:
        logger.warning(
            "❓ {} unclassified public object(s) — NOT copied (add to CIVIC_SERVING "
            "if civic-serving, else NON_SERVING): {}",
            len(unclassified),
            ", ".join(unclassified),
        )

    serving = serving_set(target)
    missing = sorted(serving - set(present))
    if missing:
        logger.warning(
            "⚠️  {} allow-listed object(s) absent from local public (not built?): {}",
            len(missing),
            ", ".join(missing),
        )

    return [r for r in present if r in serving]


def _column_defs(local_conn, name: str) -> List[Tuple[str, str]]:
    """(column_name, formatted_type) for a public relation, in column order.

    ``format_type`` gives the exact target DDL type (``character varying(4)``,
    ``jsonb``, ``numeric(10,2)``, ``text[]`` …) so the staging table matches the
    source's shape exactly and the COPY round-trips cleanly.
    """
    with local_conn.cursor() as cur:
        cur.execute(
            """
            SELECT a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod)
            FROM pg_attribute a
            WHERE a.attrelid = ('public.' || quote_ident(%s))::regclass
              AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY a.attnum
            """,
            (name,),
        )
        return [(r[0], r[1]) for r in cur.fetchall()]


# --- Incremental publish & upload cap (#4342) -----------------------------------
#
# Last-published fingerprints live locally per target at
# ``data/cache/publish_fingerprints_<target>.json``: a JSON object mapping
# table name -> {"sha256", "bytes", "rows", "published_at"}. Only the SHA-256
# digest of the COPY stream and counts are kept — never row data.

DEFAULT_FINGERPRINT_DIR = Path("data/cache")
_HASH_CHUNK_BYTES = 1024 * 1024


@dataclass(frozen=True)
class CopyResult:
    rows: int
    bytes_sent: int
    sha256: str
    skipped: bool = False


class UploadLimitReached(Exception):
    """Uploading the next table would pass --max-upload-mb; target untouched."""


def default_fingerprint_path(target: str) -> Path:
    if target not in TARGET_ENVS:
        raise ValueError(f"Unknown target {target!r}; expected one of {sorted(TARGET_ENVS)}")
    return DEFAULT_FINGERPRINT_DIR / f"publish_fingerprints_{target}.json"


def load_fingerprints(path: Path) -> Dict[str, dict]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("⚠️  Ignoring unreadable fingerprint file {} ({})", path, exc)
        return {}
    if not isinstance(data, dict):
        logger.warning("⚠️  Ignoring non-object fingerprint file {}", path)
        return {}
    return data


def save_fingerprints(path: Path, data: Dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".fp-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def hash_stream_sha256(buf) -> str:
    """Compute SHA-256 hex digest of a seekable binary stream, then rewind."""
    digest = hashlib.sha256()
    buf.seek(0)
    while True:
        chunk = buf.read(_HASH_CHUNK_BYTES)
        if not chunk:
            break
        digest.update(chunk)
    buf.seek(0)
    return digest.hexdigest()


def should_skip_unchanged(fingerprints: Dict[str, dict], name: str, digest: str) -> bool:
    entry = fingerprints.get(name)
    return isinstance(entry, dict) and entry.get("sha256") == digest


def upload_limit_problem(
    uploaded_bytes: int,
    next_bytes: int,
    max_upload_mb: Optional[float],
) -> Optional[str]:
    """None when the next upload fits within max_upload_mb; otherwise the reason."""
    if max_upload_mb is None:
        return None
    limit_bytes = max_upload_mb * _MB
    projected = uploaded_bytes + next_bytes
    if projected > limit_bytes:
        return (
            f"uploading {next_bytes / _MB:.1f} MB after {uploaded_bytes / _MB:.1f} MB sent "
            f"would reach {projected / _MB:.1f} MB, over --max-upload-mb {max_upload_mb:.1f}"
        )
    return None


def _copy_one_detailed(
    local_conn,
    neon_conn,
    name: str,
    max_shrink: float = DEFAULT_MAX_SHRINK,
    allow_shrink: bool = False,
    docs: ModelDocs | None = None,
    *,
    changed_only: bool = False,
    fingerprints: Optional[Dict[str, dict]] = None,
    uploaded_bytes: int = 0,
    max_upload_mb: Optional[float] = None,
) -> CopyResult:
    """Mirror one local public object into the target and return CopyResult.

    Raises ShrinkRefused (staging removed, target untouched) when the copy is much smaller
    than what the target serves now, unless ``allow_shrink``. Raises UploadLimitReached
    before sending when ``uploaded_bytes + nbytes > max_upload_mb * _MB``. When
    ``changed_only`` is true and the stream SHA-256 matches ``fingerprints[name]``,
    returns ``CopyResult(..., skipped=True)`` without touching the target.
    """
    cols = _column_defs(local_conn, name)
    if not cols:
        logger.warning("⏭️  {} has no columns — skipping", name)
        return CopyResult(rows=0, bytes_sent=0, sha256="", skipped=True)
    col_ddl = ", ".join(f'"{c}" {t}' for c, t in cols)
    load_tbl = f"{name}__load"

    # 1. Pull all rows out of local via COPY into a spillable buffer (memory for
    #    small relations, disk for big ones like event_documents).
    buf = tempfile.SpooledTemporaryFile(max_size=64 * 1024 * 1024, mode="w+b")
    with local_conn.cursor() as cur:
        cur.copy_expert(f'COPY (SELECT * FROM public."{name}") TO STDOUT', buf)
    nbytes = buf.tell()
    digest = hash_stream_sha256(buf)
    logger.debug("   ⬇️  {} — pulled {:.1f} MB from local", name, nbytes / _MB)

    if changed_only and fingerprints is not None and should_skip_unchanged(fingerprints, name, digest):
        buf.close()
        return CopyResult(
            rows=int(fingerprints[name].get("rows", 0) or 0),
            bytes_sent=nbytes,
            sha256=digest,
            skipped=True,
        )

    limit_err = upload_limit_problem(uploaded_bytes, nbytes, max_upload_mb)
    if limit_err:
        buf.close()
        raise UploadLimitReached(f"{name}: {limit_err}")

    # 2. Build a fresh staging table on the target and COPY the rows in.
    with neon_conn.cursor() as cur:
        cur.execute(f'DROP TABLE IF EXISTS public."{load_tbl}"')
        cur.execute(f'CREATE TABLE public."{load_tbl}" ({col_ddl})')
        cur.copy_expert(f'COPY public."{load_tbl}" FROM STDIN', buf)
        cur.execute(f'SELECT count(*) FROM public."{load_tbl}"')
        rows = cur.fetchone()[0]
        logger.debug("   ⬆️  {} — staged {:,} rows on target, swapping…", name, rows)

        # 3. Atomic swap: drop whatever public.<name> is now (view OR table),
        #    rename staging into place. Window without the object = this txn only.
        cur.execute(
            "SELECT relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relname = %s",
            (name,),
        )
        existing = cur.fetchone()
        keys: List[str] = []
        if existing and existing[0] in ("r", "p"):
            cur.execute(f'SELECT count(*) FROM public."{name}"')
            problem = shrink_problem(cur.fetchone()[0], rows, max_shrink)
            if problem and not allow_shrink:
                neon_conn.rollback()  # the staging table was made in this transaction: it goes too
                buf.close()
                raise ShrinkRefused(f"{name}: {problem}; pass --allow-shrink if this is right")
            if problem:
                logger.warning("⚠️  {} shrinks {} (--allow-shrink)", name, problem)
            keys = _target_keys(cur, name)
        if existing and existing[0] == "v":
            cur.execute(f'DROP VIEW IF EXISTS public."{name}" CASCADE')
        elif existing and existing[0] == "m":
            cur.execute(f'DROP MATERIALIZED VIEW IF EXISTS public."{name}" CASCADE')
        elif existing:
            cur.execute(f'DROP TABLE IF EXISTS public."{name}" CASCADE')
        cur.execute(f'ALTER TABLE public."{load_tbl}" RENAME TO "{name}"')
        for ddl in keys:
            cur.execute(ddl)
        if keys:
            logger.debug("   🔑 {} — {} key/index statement(s) re-created", name, len(keys))
    neon_conn.commit()
    buf.close()
    if docs:
        apply_comments(neon_conn, name, docs, [c for c, _ in cols])
    for ddl in TARGET_INDEXES.get(name, []):
        with neon_conn.cursor() as cur:
            cur.execute(ddl)
        neon_conn.commit()
        logger.debug("   🗂️  {} — index built on target", name)
    return CopyResult(rows=rows, bytes_sent=nbytes, sha256=digest, skipped=False)


def _copy_one(
    local_conn,
    neon_conn,
    name: str,
    max_shrink: float = DEFAULT_MAX_SHRINK,
    allow_shrink: bool = False,
    docs: ModelDocs | None = None,
) -> int:
    """Mirror one local public object into the target as a table. Returns rows.

    Raises ShrinkRefused (staging removed, target untouched) when the copy is much smaller
    than what the target serves now, unless ``allow_shrink``. After the swap the table and
    column comments in ``docs`` are set again (#4205).
    """
    return _copy_one_detailed(local_conn, neon_conn, name, max_shrink, allow_shrink, docs).rows



# --- Size budget (#387) ---------------------------------------------------------
#
# Neon's free tier caps the WHOLE project at 512 MB. The allow-list keeps heavy
# objects out, but allow-listed tables grow with every crawl, so before copying we
# project the target's size and refuse when it would pass the budget:
#   final = target size now - target size of the objects being replaced
#           + estimated size of the incoming copies
#   peak  = final + the largest object being replaced (each object is loaded into
#           a staging table before the old one is dropped, so for a moment both exist)
# Refuse when final > --max-mb (default NEON_MAX_MB or 480: headroom under 512) or
# peak > the hard cap. Incoming size is estimated from the local rows: the summed
# column sizes plus Postgres's per-row overhead, times a page-fill factor. Plain
# copies carry no indexes, so that's close to what lands.

NEON_HARD_CAP_MB = 512
DEFAULT_MAX_MB = 480
_ROW_OVERHEAD_BYTES = 28  # tuple header + line pointer
_PAGE_FILL_FACTOR = 1.15
_MB = 1024 * 1024


@dataclass(frozen=True)
class SizeProjection:
    target_now_bytes: int
    replaced_bytes: int
    incoming_bytes: int
    largest_replaced_bytes: int

    @property
    def final_bytes(self) -> int:
        return max(0, self.target_now_bytes - self.replaced_bytes + self.incoming_bytes)

    @property
    def peak_bytes(self) -> int:
        return self.final_bytes + self.largest_replaced_bytes


def estimate_copy_bytes(column_bytes: int, row_count: int) -> int:
    """Bytes a plain (index-free) copy of these rows takes in Postgres, roughly."""
    return int((column_bytes + row_count * _ROW_OVERHEAD_BYTES) * _PAGE_FILL_FACTOR)


def budget_problem(p: SizeProjection, max_mb: float, hard_cap_mb: float = NEON_HARD_CAP_MB) -> Optional[str]:
    """None when the copy fits; otherwise the reason it doesn't."""
    final_mb, peak_mb = p.final_bytes / _MB, p.peak_bytes / _MB
    if final_mb > max_mb:
        return f"projected size {final_mb:.0f} MB is over the {max_mb:.0f} MB budget"
    if peak_mb > hard_cap_mb:
        return f"peak during the swap {peak_mb:.0f} MB is over Neon's {hard_cap_mb:.0f} MB cap"
    return None


# Indexes built on the target after a table is copied (the copy itself carries none).
# event_meeting_document is served without a stored tsvector (#557); document search matches
# this exact expression (api/routes/search_postgres.py `_MEETING_DOC_TSV`, search.py), so the
# index must use the same one. Without it that search takes seconds; with it, milliseconds.
TARGET_INDEXES: Dict[str, List[str]] = {
    "event_meeting_document": [
        "CREATE INDEX IF NOT EXISTS event_meeting_document_fts_idx ON public.event_meeting_document "
        "USING gin ((to_tsvector('english', coalesce(content, '') || ' ' || coalesce(meeting_title, '') "
        "|| ' ' || coalesce(body_name, ''))))"
    ],
    # Meeting search matches passages on this expression (meeting_passage_where, #4140).
    "data_center_meeting_mention": [
        "CREATE INDEX IF NOT EXISTS dc_meeting_mention_evidence_fts_idx ON public.data_center_meeting_mention "
        "USING gin (to_tsvector('english', evidence))"
    ],
}
# Bytes those indexes add (measured locally), counted in the size projection.
TARGET_INDEX_BYTES: Dict[str, int] = {
    "event_meeting_document": 9 * 1024 * 1024,
    "data_center_meeting_mention": 5 * 1024 * 1024,
}


def _local_object_bytes(local_conn, name: str) -> int:
    with local_conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT coalesce(sum(pg_column_size(t.*)), 0)::bigint, count(*)::bigint FROM public.{} t").format(
                sql.Identifier(name)
            )
        )
        column_bytes, rows = cur.fetchone()
    return estimate_copy_bytes(int(column_bytes), int(rows)) + TARGET_INDEX_BYTES.get(name, 0)


def _target_sizes(neon_conn, names: List[str]) -> Tuple[int, Dict[str, int]]:
    """(database size, {name: current size}) on the target; missing objects are 0."""
    with neon_conn.cursor() as cur:
        cur.execute("SELECT pg_database_size(current_database())::bigint")
        db_bytes = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT c.relname, pg_total_relation_size(c.oid)::bigint
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'm') AND c.relname = ANY(%s)
            """,
            (names,),
        )
        sizes = {r[0]: int(r[1]) for r in cur.fetchall()}
    neon_conn.commit()
    return db_bytes, sizes


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy local public serving objects to a Neon public schema.",
    )
    parser.add_argument(
        "--target",
        choices=sorted(TARGET_ENVS),
        default="prod",
        help=(
            "prod=NEON_DATABASE_URL (default), dev=NEON_DATABASE_URL_DEV, "
            "lakebase=LAKEBASE_PUBLISH_DATABASE_URL or LAKEBASE_DATABASE_URL (production since 2026-12-07)."
        ),
    )
    parser.add_argument(
        "--from-dbt-run",
        default=None,
        metavar="RUN_RESULTS_JSON",
        help="Publish only served objects whose model succeeded in this dbt run_results.json (daily mode).",
    )
    parser.add_argument(
        "--max-shrink",
        type=float,
        default=DEFAULT_MAX_SHRINK,
        help=f"Refuse a table that loses more than this share of its rows (default {DEFAULT_MAX_SHRINK}).",
    )
    parser.add_argument(
        "--allow-shrink",
        action="store_true",
        help="Swap tables even when they shrink past --max-shrink.",
    )
    parser.add_argument(
        "--only",
        nargs="*",
        default=None,
        help="Restrict to these object names (default: all serving objects).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List the objects that would be copied and exit.",
    )
    parser.add_argument(
        "--lock-timeout",
        default="30s",
        help=(
            "Postgres lock_timeout for the target session (default 30s). The "
            "atomic swap's DROP needs AccessExclusive on public.<name>; if the "
            "live prod API is reading it the DROP would otherwise hang forever. "
            "With a timeout it fails that one object loudly and the run continues."
        ),
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=float(os.getenv("NEON_MAX_MB", DEFAULT_MAX_MB)),
        help=(
            f"Refuse the copy when the target's projected size passes this (default "
            f"NEON_MAX_MB or {DEFAULT_MAX_MB}; Neon's free tier caps the project at "
            f"{NEON_HARD_CAP_MB} MB)."
        ),
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("API_BASE_URL", ""),
        help=(
            "API base URL to notify via POST /api/admin/cache-version after a lakebase publish "
            "(default API_BASE_URL; requires API_CACHE_ADMIN_SECRET, #3551)."
        ),
    )
    parser.add_argument(
        "--no-comments",
        action="store_true",
        help=(
            "Don't re-apply the dbt table and column descriptions as comments after each swap "
            "(default: read them from dbt_project/target/manifest.json, #4205)."
        ),
    )
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help=(
            "Skip tables whose COPY stream SHA-256 matches the last published fingerprint "
            "(stored locally in data/cache/publish_fingerprints_<target>.json, #4342)."
        ),
    )
    parser.add_argument(
        "--max-upload-mb",
        type=float,
        default=None,
        help=(
            "Stop before uploading a table whose COPY bytes would push this run's total "
            "past this cap in MiB (exits 6, #4342)."
        ),
    )
    parser.add_argument(
        "--fingerprint-file",
        type=Path,
        default=None,
        help="Override the local fingerprint cache path (default: data/cache/publish_fingerprints_<target>.json).",
    )
    args = parser.parse_args(argv)

    if args.max_upload_mb is not None and args.max_upload_mb <= 0:
        logger.error("❌ --max-upload-mb must be positive (got {})", args.max_upload_mb)
        return 2

    logger.info("📡 Connecting to local warehouse...")
    local_url = LOCAL_DB_URL or _resolve_local_db_url()
    local_conn = psycopg2.connect(local_url)
    # Reads must not hold AccessShareLocks across the whole run, or a concurrent
    # dbt rebuild of local public (DROP VIEW … AccessExclusiveLock) blocks behind
    # us. Autocommit releases each COPY's lock as soon as it finishes.
    local_conn.autocommit = True

    if args.only:
        # Explicit --only bypasses the civic allow-list (escape hatch for
        # targeted copies / a paid target), but never the runtime deny-list.
        wanted = set(args.only)
        skipped_runtime = wanted & RUNTIME_OWNED
        if skipped_runtime:
            logger.warning(
                "🚫 Refusing runtime/app-owned table(s): {} — these are never mirrored.",
                ", ".join(sorted(skipped_runtime)),
            )
        forced_heavy = wanted & NON_SERVING
        if forced_heavy:
            logger.warning(
                "⚠️  --only includes non-serving money/MDM object(s): {} — these "
                "exceed the 512 MB free-tier cap and will fail there.",
                ", ".join(sorted(forced_heavy)),
            )
        objects = sorted(wanted - RUNTIME_OWNED)
        logger.info("🗂️  {} object(s) to copy (--only override)", len(objects))
    else:
        objects = _serving_objects(local_conn, args.target)
        logger.info(
            "🗂️  {} civic-serving object(s) to copy "
            "(runtime + nonprofit/MDM money graph excluded)",
            len(objects),
        )

    if args.from_dbt_run:
        built = dbt_run_models(args.from_dbt_run)
        objects = [o for o in objects if o in built]
        logger.info("🧱 {} object(s) rebuilt in {} (--from-dbt-run)", len(objects), args.from_dbt_run)
        if not objects:
            logger.info("Nothing to publish.")
            local_conn.close()
            return 0

    fp_path = args.fingerprint_file or default_fingerprint_path(args.target)
    fingerprints = load_fingerprints(fp_path)
    incoming = {o: _local_object_bytes(local_conn, o) for o in objects}
    if args.dry_run:
        for o in objects:
            cached = " (fingerprint saved)" if args.changed_only and o in fingerprints else ""
            logger.info("   • {} (~{:.1f} MB){}", o, incoming[o] / _MB, cached)
        total_mb = sum(incoming.values()) / _MB
        budget = f"budget {args.max_mb:.0f} MB" if args.target in NEON_TARGETS else "no size budget"
        upload_note = ""
        if args.max_upload_mb is not None:
            status = "OVER LIMIT" if total_mb > args.max_upload_mb else "within limit"
            upload_note = f", upload cap {args.max_upload_mb:.1f} MB ({status})"
        logger.info("   total incoming ~{:.1f} MB ({}{})", total_mb, budget, upload_note)
        local_conn.close()
        return 0

    neon_url = _target_url(args.target)
    if not neon_url:
        logger.error("❌ {} not set — cannot target {}", " or ".join(TARGET_ENVS[args.target]), args.target)
        local_conn.close()
        return 1

    if _same_database(neon_url, local_url):
        logger.error(
            "🛑 Target ({}) resolves to the LOCAL warehouse — refusing. Copying "
            "public onto itself would drop the local serving views. Point "
            "{} at a real remote Neon host.",
            urlparse(neon_url).hostname,
            " or ".join(TARGET_ENVS[args.target]),
        )
        local_conn.close()
        return 1

    # Preflight: resolve the Neon host before doing anything. A VPN/split-DNS
    # blip (common on WSL2) makes the hostname unresolvable; catch it here and
    # exit with a clear operator message instead of a mid-run psycopg2 traceback.
    dns_err = _preflight_resolves(neon_url)
    if dns_err:
        logger.error(dns_err)
        local_conn.close()
        return 3  # distinct exit code: network/DNS, not a data error

    logger.warning(
        "🚀 Copying local public → Neon **{}** public ({} objects)",
        args.target.upper(),
        len(objects),
    )
    # Connect with a few quick retries: a transient resolver hiccup right after a
    # clean preflight just means the VPN flapped — back off briefly and retry.
    neon_conn = None
    for attempt in range(1, 4):
        try:
            neon_conn = psycopg2.connect(neon_url, connect_timeout=15)
            break
        except psycopg2.OperationalError as exc:
            if _is_dns_failure(exc):
                logger.error(_vpn_dns_message(urlparse(neon_url).hostname, str(exc).strip()))
                local_conn.close()
                return 3
            if attempt == 3:
                logger.error("❌ Could not connect to Neon after {} tries: {}", attempt, exc)
                local_conn.close()
                return 1
            logger.warning("⏳ Neon connect attempt {}/3 failed ({}); retrying…", attempt, exc)
            time.sleep(2 * attempt)
    # Bound how long the swap waits to acquire a lock. The DROP CASCADE on
    # public.<name> needs AccessExclusive; behind a live prod-API read it would
    # hang indefinitely. lock_timeout turns that into a fast, logged per-object
    # failure (the next run retries it) instead of a silent stall. It does NOT
    # cap a legitimately long COPY — only the wait to grab a lock.
    with neon_conn.cursor() as cur:
        cur.execute("SET lock_timeout = %s", (args.lock_timeout,))
    neon_conn.commit()

    # Size budget (#387): refuse before touching anything if the copy won't fit.
    db_bytes, target_sizes = _target_sizes(neon_conn, objects)
    projection = SizeProjection(
        target_now_bytes=db_bytes,
        replaced_bytes=sum(target_sizes.values()),
        incoming_bytes=sum(incoming.values()),
        largest_replaced_bytes=max(target_sizes.values(), default=0),
    )
    logger.info(
        "📏 Neon {} now {:.0f} MB → projected {:.0f} MB (peak {:.0f} MB) · budget {:.0f} MB, cap {} MB",
        args.target, db_bytes / _MB, projection.final_bytes / _MB, projection.peak_bytes / _MB,
        args.max_mb, NEON_HARD_CAP_MB,
    )
    problem = budget_problem(projection, args.max_mb) if args.target in NEON_TARGETS else None
    if problem:
        biggest = sorted(incoming.items(), key=lambda kv: kv[1], reverse=True)[:8]
        logger.error("🛑 Not copying: {}. Largest incoming objects:", problem)
        for name, size in biggest:
            logger.error("   • {} ~{:.1f} MB (now {:.1f} MB on target)", name, size / _MB, target_sizes.get(name, 0) / _MB)
        logger.error("Drop or slim an object (CIVIC_SERVING), or pass --only for a targeted copy.")
        local_conn.close()
        neon_conn.close()
        return 4  # distinct exit code: over the size budget

    docs: ModelDocs = {} if args.no_comments else load_model_docs()
    if docs:
        logger.info("📝 Re-applying comments from the dbt manifest ({} documented relation(s))", len(docs))

    ok, skipped, failed, refused = 0, 0, 0, 0
    uploaded_bytes, skipped_bytes = 0, 0
    limit_hit = False
    t_run = time.perf_counter()
    try:
        for i, name in enumerate(objects, 1):
            logger.info("▶️  [{}/{}] {} — copying…", i, len(objects), name)
            t0 = time.perf_counter()
            try:
                result = _copy_one_detailed(
                    local_conn,
                    neon_conn,
                    name,
                    args.max_shrink,
                    args.allow_shrink,
                    docs,
                    changed_only=args.changed_only,
                    fingerprints=fingerprints,
                    uploaded_bytes=uploaded_bytes,
                    max_upload_mb=args.max_upload_mb,
                )
                if result.skipped:
                    skipped += 1
                    skipped_bytes += result.bytes_sent
                    logger.info(
                        "⏭️  [{}/{}] {} — unchanged ({:.1f} MB skipped)",
                        i, len(objects), name, result.bytes_sent / _MB,
                    )
                    continue
                uploaded_bytes += result.bytes_sent
                if args.target not in NEON_TARGETS:  # Neon's size budget has no room for them
                    built = add_warehouse_keys(local_conn, neon_conn, name)
                    if built:
                        logger.info("   🔑 {} — {} warehouse key(s) and index(es) built", name, built)
                if result.sha256:
                    fingerprints[name] = {
                        "sha256": result.sha256,
                        "bytes": result.bytes_sent,
                        "rows": result.rows,
                        "published_at": datetime.now(UTC).isoformat(),
                    }
                    save_fingerprints(fp_path, fingerprints)
                logger.success(
                    "✅ [{}/{}] {} — {:,} rows ({:.1f} MB) in {:.1f}s",
                    i, len(objects), name, result.rows, result.bytes_sent / _MB, time.perf_counter() - t0,
                )
                ok += 1
            except UploadLimitReached as exc:
                logger.error("🛑 [{}/{}] stopping before upload: {}", i, len(objects), exc)
                limit_hit = True
                break
            except ShrinkRefused as exc:
                logger.error("🛑 [{}/{}] not swapped: {}", i, len(objects), exc)
                refused += 1
            except Exception as exc:  # noqa: BLE001 — isolate per-object failure
                # A VPN flap mid-run kills the live socket; every remaining object
                # would fail the same way. Detect it, say so once, and abort the
                # rest rather than logging N identical broken-connection errors.
                if _is_dns_failure(exc) or getattr(neon_conn, "closed", 0):
                    logger.error(_vpn_dns_message(urlparse(neon_url).hostname, str(exc).strip()))
                    logger.error(
                        "🛑 Aborting after {}/{} objects (connection lost). "
                        "Re-run once the VPN/DNS is stable; copied objects persist.",
                        i - 1, len(objects),
                    )
                    failed += 1
                    break
                try:
                    neon_conn.rollback()
                except Exception:  # noqa: BLE001 — rollback on a dead conn is moot
                    pass
                logger.error(
                    "❌ [{}/{}] {} failed after {:.1f}s: {}",
                    i, len(objects), name, time.perf_counter() - t0, exc,
                )
                failed += 1
    finally:
        local_conn.close()
        neon_conn.close()

    cap_note = f" (cap {args.max_upload_mb:.1f} MB hit)" if limit_hit else ""
    logger.info(
        "📊 Copied {} ok ({:.1f} MB sent), skipped {} unchanged ({:.1f} MB), {} failed, {} refused (shrink) in {:.1f}s{}",
        ok, uploaded_bytes / _MB, skipped, skipped_bytes / _MB, failed, refused, time.perf_counter() - t_run, cap_note,
    )
    if args.target == "lakebase" and ok > 0 and failed == 0 and args.api_url.strip():
        from hosting.warm_api import push_cache_version

        push_cache_version(args.api_url.strip())
    if failed:
        return 1
    if limit_hit:
        return 6
    return 5 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
