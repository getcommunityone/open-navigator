---
pr: 5739
branch: feat/5700-archive-meetings-on-site
title: "feat(meetings): archive.org meetings are on the site, with their words, counted once (#5700)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: c71c721a9f34fe141ffc2d7d872ed13884b7d2d1
verdict: approve-with-nits
---

# PR Review: feat(meetings): archive.org meetings are on the site, with their words, counted once (#5700)

## Summary

Automated review (#648) for PR #5739 on `feat/5700-archive-meetings-on-site`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/record_place.py`
- `api/routes/internet_archive_meetings.py`
- `api/routes/meeting_official_documents.py`
- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `api/routes/search_postgres.py`
- `dbt_project/contracts/meeting_internet_archive.odcs.yaml`
- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/guard_no_lost_keys.sql`
- `dbt_project/macros/is_copy_candidate.sql`
- `dbt_project/macros/unsafe_listing_pattern.sql`
- `dbt_project/models/intermediate/int_event_documents__source.sql`
- `dbt_project/models/intermediate/int_meeting_copy__youtube.sql`
- `dbt_project/models/intermediate/int_meeting_copy__youtube_group.sql`
- `dbt_project/models/intermediate/int_recorded_meeting__placed.sql`
- `dbt_project/models/intermediate/int_youtube_transcript_fingerprint.sql`
- `dbt_project/models/marts/_schema_meeting_internet_archive.yml`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/event_documents.sql`
- `dbt_project/models/marts/meeting_bill_link.sql`
- `dbt_project/models/marts/meeting_internet_archive.sql`
- `dbt_project/models/marts/meeting_source_map.sql`
- `dbt_project/models/marts/place_transcribed_meeting.sql`
- `dbt_project/models/staging/_schema_stg_internet_archive.yml`
- `dbt_project/models/staging/stg_internet_archive__transcript.sql`
- `packages/hosting/src/hosting/archive_meetings_nightly.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_archive_meetings_nightly_5699.py`
- `tests/db/test_archive_meetings_5700.py`
- `tests/test_archive_meetings_on_site_5700.py`
- `web_app/src/api/internetArchiveMeetings.ts`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingVideoContext.dock.test.tsx`
- `web_app/src/components/MeetingVideoContext.tsx`
- `web_app/src/components/RecordingPlayer.tsx`
- `web_app/src/components/archiveOrgMeetings.test.tsx`
- `web_app/src/components/place/ArchiveOrgMeetingsList.tsx`
- `web_app/src/components/record/OfficialDocuments.tsx`
- `web_app/src/components/record/RecordSource.tsx`
- …and 10 more

## CI Status

See the PR checks on `c71c721a9f34`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve-with-nits**
