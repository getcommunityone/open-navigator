---
pr: 5756
branch: feat/5754-blocked-sites-queue
title: "feat(ingestion): websites that block us go in a queue a person can click through (#5754)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: d72ece5f91d0ec95f56aee51c5dda76fce7c95a2
verdict: approve
---

# PR Review: feat(ingestion): websites that block us go in a queue a person can click through (#5754)

## Summary

Automated review (#648) for PR #5756 on `feat/5754-blocked-sites-queue`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/save_page_queue.py`
- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/models/staging/_sources_website_lookup.yml`
- `packages/scrapers/src/scrapers/state_directories/save_page_queue.py`
- `packages/scrapers/tests/test_save_page_queue_government_5754.py`
- `tests/test_api_save_page_queue_2767.py`
- `web_app/src/api/websiteLookup.ts`
- `web_app/src/components/websiteLookup/SavePageQueue.test.tsx`
- `web_app/src/components/websiteLookup/SavePageQueue.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/savePageQueue.test.ts`
- `web_app/src/utils/savePageQueue.ts`
- `web_docs/docs/data-sources/google-website-lookup.md`

## CI Status

See the PR checks on `d72ece5f91d0`.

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
