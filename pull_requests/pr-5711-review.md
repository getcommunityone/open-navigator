---
pr: 5711
branch: feat/5699-archive-org-transcripts
title: "feat(ingestion): archive.org's free meeting transcripts, with their town, every night (#5699)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 8fe9991a0e0803c23428fc1c86e70bc40cdb345b
verdict: approve
---

# PR Review: feat(ingestion): archive.org's free meeting transcripts, with their town, every night (#5699)

## Summary

Automated review (#648) for PR #5711 on `feat/5699-archive-org-transcripts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_internet_archive_meeting.yml`
- `dbt_project/models/intermediate/int_internet_archive__meeting_place.sql`
- `dbt_project/models/staging/_sources_internet_archive.yml`
- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/hosting/src/hosting/archive_meetings_nightly.py`
- `packages/hosting/systemd/archive-meetings-nightly.service`
- `packages/hosting/systemd/archive-meetings-nightly.timer`
- `packages/hosting/tests/test_archive_meetings_nightly_5699.py`
- `packages/ingestion/src/ingestion/internet_archive/captions.py`
- `packages/ingestion/src/ingestion/internet_archive/catalog.py`
- `packages/ingestion/tests/test_internet_archive_captions_5012.py`
- `packages/ingestion/tests/test_internet_archive_captions_5699.py`
- `web_app/src/components/batch/stageReporting.test.ts`
- `web_app/src/components/batch/stageReporting.ts`
- `web_docs/docs/development/internet-archive-community-media.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `8fe9991a0e08`.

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

**approve**
