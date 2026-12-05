---
pr: 1932
branch: feat/1846-headline-cards
title: "feat(stories): show AI meeting headlines on meeting cards (#1846)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 98b205b52d9176d807369cb10ee50653b499d2c9
verdict: approve
---

# PR Review: feat(stories): show AI meeting headlines on meeting cards (#1846)

## Summary

Automated review (#648) for PR #1932 on `feat/1846-headline-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/headline.py`
- `api/privacy_redaction.py`
- `api/routes/meeting_browse.py`
- `api/routes/meetings.py`
- `api/routes/topics.py`
- `dbt_project/contracts/meeting_headline.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/strip_street_address.sql`
- `dbt_project/models/marts/_schema_meeting_headline.yml`
- `dbt_project/models/marts/meeting_headline.sql`
- `dbt_project/models/staging/_schema_stg_meeting_headline_ai.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_meeting_headline_ai.sql`
- `dbt_project/tests/assert_meeting_headline_no_street_address.sql`
- `dbt_project/tests/assert_strip_street_address_rule.sql`
- `pull_requests/pr-1927-review.md`
- `pull_requests/pr-1931-review.md`
- `tests/test_api_meeting_headline.py`
- `web_app/src/api/meetings.ts`
- `web_app/src/api/topics.ts`
- `web_app/src/components/HeadlineSummary.test.tsx`
- `web_app/src/components/HeadlineSummary.tsx`
- `web_app/src/components/MeetingCardList.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_docs/docs/development/meeting-headline-serving.md`

## CI Status

See the PR checks on `98b205b52d91`.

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
