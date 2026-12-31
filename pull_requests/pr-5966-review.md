---
pr: 5966
branch: feat/5965-block-picker
title: "feat(web_app): find your Census block on a map after a ZIP code"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 28aedaa7edc86b0007bbfca093efe861314da64b
verdict: approve
---

# PR Review: feat(web_app): find your Census block on a map after a ZIP code

## Summary

Automated review (#648) for PR #5966 on `feat/5965-block-picker`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/block/BlockPicker.test.tsx`
- `web_app/src/components/block/BlockPicker.tsx`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/censusBlocks.test.ts`
- `web_app/src/utils/censusBlocks.ts`
- `web_docs/docs/development/my-block-around-you.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `28aedaa7edc8`.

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
