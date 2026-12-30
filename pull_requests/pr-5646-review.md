---
pr: 5646
branch: feat/5632-officials-votes
title: "feat(places): show how each official voted on our topics"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 504283f71602fc4425440ddc71880e76fd65f528
verdict: approve
---

# PR Review: feat(places): show how each official voted on our topics

## Summary

Automated review (#648) for PR #5646 on `feat/5632-officials-votes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/official_votes.py`
- `dbt_project/contracts/meeting_roll_call.odcs.yaml`
- `dbt_project/contracts/meeting_roll_call_item.odcs.yaml`
- `dbt_project/contracts/meeting_roll_call_topic.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_meeting_roll_call_tables.sql`
- `dbt_project/macros/not_for_a_general_audience.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_platform_meeting__roll_call.sql`
- `dbt_project/models/marts/_schema_meeting_roll_call.yml`
- `dbt_project/models/marts/meeting_roll_call.sql`
- `dbt_project/models/marts/meeting_roll_call_item.sql`
- `dbt_project/models/marts/meeting_roll_call_topic.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_meeting_roll_call__item.sql`
- `dbt_project/models/staging/stg_platform_meeting__vote.sql`
- `dbt_project/tests/assert_meeting_roll_call_is_safe_to_show_5632.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/meetings/clerk_record.py`
- `packages/ingestion/tests/test_clerk_record_5632.py`
- `tests/test_api_official_votes_5632.py`
- `web_app/src/api/officialVotes.ts`
- `web_app/src/components/place/OfficialVotes.test.tsx`
- `web_app/src/components/place/OfficialVotes.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownSections.tsx`
- `web_docs/docs/development/officials-votes.md`

## CI Status

See the PR checks on `504283f71602`.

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
