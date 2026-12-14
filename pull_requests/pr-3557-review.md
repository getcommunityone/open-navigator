---
pr: 3557
branch: feat/3555-place-paper
title: "feat(editions): place paper on every place page, the launch version of the weekly edition"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 4cd4b35215a99aceb25b21c457800f1c9b263d86
verdict: approve
---

# PR Review: feat(editions): place paper on every place page, the launch version of the weekly edition

## Summary

Automated review (#648) for PR #3557 on `feat/3555-place-paper`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `dbt_project/contracts/weekly_edition_item.odcs.yaml`
- `dbt_project/models/intermediate/int_weekly_edition__source.sql`
- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `tests/test_api_editions.py`
- `web_app/src/components/PlacePaper.test.tsx`
- `web_app/src/components/PlacePaper.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `4cd4b35215a9`.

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
