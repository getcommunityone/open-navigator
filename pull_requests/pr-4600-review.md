---
pr: 4600
branch: feat/4584-live-week
title: "feat(editions): the town page shows this week so far; the newsletter stays weekly (#4584)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 68d8c92b9a6338d07d26d4f829cd0dbff48e074a
verdict: approve
---

# PR Review: feat(editions): the town page shows this week so far; the newsletter stays weekly (#4584)

## Summary

Automated review (#648) for PR #4600 on `feat/4584-live-week`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/weekly_edition_live_item.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `dbt_project/models/marts/weekly_edition_live_item.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4600-review.md`
- `tests/test_api_editions.py`
- `web_app/src/api/editions.ts`
- `web_app/src/components/PlacePaper.test.tsx`
- `web_app/src/components/home/HomeYourTown.test.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `68d8c92b9a63`.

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
