---
pr: 4690
branch: feat/1158-decision-map-geoid
title: "feat(map): add geoid to decision map pins via event_meeting_jurisdiction (#1158)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 800d07b90b8725f3f8ff07bc4281eff41f129bda
verdict: approve
---

# PR Review: feat(map): add geoid to decision map pins via event_meeting_jurisdiction (#1158)

## Summary

Automated review (#648) for PR #4690 on `feat/1158-decision-map-geoid`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decisions.py`
- `dbt_project/contracts/event_meeting_jurisdiction.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_event_meeting_jurisdiction.yml`
- `dbt_project/models/marts/event_meeting_jurisdiction.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4690-review.md`
- `tests/test_api_decision_map_geoid.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/decisionPopup.test.ts`
- `web_app/src/lib/decisionPopup.ts`
- `web_app/src/pages/DecisionsMapPage.tsx`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `800d07b90b87`.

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
