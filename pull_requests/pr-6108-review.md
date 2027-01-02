---
pr: 6108
branch: feat/6107-block-by-address
title: "feat(near-home): choose your block by address or nearest intersection, named by its streets (#6107)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: c98214f0a2af613131a5bec547d52eee800f9625
verdict: approve
---

# PR Review: feat(near-home): choose your block by address or nearest intersection, named by its streets (#6107)

## Summary

Automated review (#648) for PR #6108 on `feat/6107-block-by-address`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/block_finder.py`
- `api/routes/geocode.py`
- `api/routes/near_home.py`
- `tests/test_near_home_find_6107.py`
- `web_app/src/components/block/BlockPicker.tsx`
- `web_app/src/components/block/FoundBlocks.test.tsx`
- `web_app/src/components/block/FoundBlocks.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/cornerPicture.ts`
- `web_docs/docs/development/my-block-around-you.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `c98214f0a2af`.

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
