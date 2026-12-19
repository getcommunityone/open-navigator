---
pr: 4700
branch: feat/4677-body-member-speaking
title: "feat(bodies): show how many read meetings each official spoke in"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: b6674542cf514ad8f9c9e48e9daf01005c9b0ffd
verdict: approve
---

# PR Review: feat(bodies): show how many read meetings each official spoke in

## Summary

Automated review (#648) for PR #4700 on `feat/4677-body-member-speaking`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_bodies.py`
- `dbt_project/contracts/body_member_speaking.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_meeting_turn_roster_match.sql`
- `dbt_project/models/marts/_schema_body_member_speaking.yml`
- `dbt_project/models/marts/body_member_speaking.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_governing_bodies.py`
- `web_app/src/components/bodies/MemberCards.test.tsx`
- `web_app/src/components/bodies/MemberCards.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/governingBodies.test.ts`
- `web_app/src/lib/governingBodies.ts`
- `web_docs/docs/development/body-member-speaking.md`
- `web_docs/docs/development/governing-bodies.md`

## CI Status

See the PR checks on `b6674542cf51`.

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
