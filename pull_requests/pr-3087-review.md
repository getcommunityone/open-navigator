---
pr: 3087
branch: feat/3076-load-pass2-readings
title: "feat(data): load the checked Claude meeting reads into the warehouse (#3076)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: c5c7fae4c02d290945ac0e437ce94a3ec0cb1ab0
verdict: request-changes
---

# PR Review: feat(data): load the checked Claude meeting reads into the warehouse (#3076)

## Summary

Automated review (#648) for PR #3087 on `feat/3076-load-pass2-readings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading.odcs.yaml`
- `dbt_project/contracts/meeting_reading_side.odcs.yaml`
- `dbt_project/contracts/meeting_reading_vote.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_reading.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading.sql`
- `dbt_project/models/marts/meeting_reading_side.sql`
- `dbt_project/models/marts/meeting_reading_vote.sql`
- `dbt_project/models/marts/topic_place_reading.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_pass2.sql`
- `dbt_project/models/staging/meetings/stg_meeting_pass2_turn.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/llm/src/llm/claude/load_pass2.py`
- `packages/llm/src/llm/claude/tests/test_load_pass2.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `c5c7fae4c02d`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
