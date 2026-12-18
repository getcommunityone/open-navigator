---
pr: 4639
branch: feat/4605-place-lists-held-meetings
title: "feat(meetings): place meeting lists show held 2025-26 transcribed and platform meetings"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 4abe88b0a6d2e68cf77a8afe03a91c4349e5780c
verdict: approve
---

# PR Review: feat(meetings): place meeting lists show held 2025-26 transcribed and platform meetings

## Summary

Automated review (#648) for PR #4639 on `feat/4605-place-lists-held-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `dbt_project/contracts/place_platform_meeting.odcs.yaml`
- `dbt_project/contracts/place_transcribed_meeting.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/platform_meeting_body_key.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_place_platform_meeting.yml`
- `dbt_project/models/marts/_schema_place_transcribed_meeting.yml`
- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/models/marts/place_transcribed_meeting.sql`
- `dbt_project/tests/assert_place_platform_meeting_not_a_listed_meeting.sql`
- `dbt_project/tests/assert_place_platform_meeting_one_per_body_day.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_place_meeting_list_4605.py`
- `web_app/src/api/meetings.ts`
- `web_app/src/components/MeetingCardList.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/whatsNewCard.test.ts`
- `web_app/src/utils/whatsNewCard.ts`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `4abe88b0a6d2`.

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
