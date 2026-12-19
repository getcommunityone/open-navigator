---
pr: 4812
branch: feat/3354-place-decided-items
title: "feat(places): every decided item with vote, amount, location and businesses (#3354)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 5dd7924dc4e98193048470de1aedb687143b2ecf
verdict: request-changes
---

# PR Review: feat(places): every decided item with vote, amount, location and businesses (#3354)

## Summary

Automated review (#648) for PR #4812 on `feat/3354-place-decided-items`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/place_decisions.py`
- `dbt_project/contracts/meeting_decision_item.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_decision_item.yml`
- `dbt_project/models/marts/meeting_decision_item.sql`
- `dbt_project/tests/assert_meeting_decision_item_has_meeting_and_place.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_place_decisions.py`
- `web_app/src/api/placeDecisions.ts`
- `web_app/src/components/place/PlaceDecisionsList.test.tsx`
- `web_app/src/components/place/PlaceDecisionsList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownSections.tsx`
- `web_docs/docs/development/place-decided-items.md`

## CI Status

See the PR checks on `5dd7924dc4e9`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible hard-coded financial figure in a served path (No Fabricated Data).

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
