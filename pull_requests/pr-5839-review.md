---
pr: 5839
branch: fix/5833-reels-row-words
title: "fix(home): each Reels clip says what it is about, and the row says what it counts"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 9571b46cb2d05eb912650970ac31bc6ecfb3570e
verdict: approve
---

# PR Review: fix(home): each Reels clip says what it is about, and the row says what it counts

## Summary

Automated review (#648) for PR #5839 on `fix/5833-reels-row-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `pull_requests/assets/5833/r-pc-strip.png`
- `pull_requests/assets/5833/r-ph-strip.png`
- `tests/test_api_reels_5432.py`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `9571b46cb2d0`.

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
