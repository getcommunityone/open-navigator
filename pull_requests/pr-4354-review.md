---
pr: 4354
branch: fix/4353-nonprofits-people-copy
title: "fix(web_app): drop the pressure copy and broken filters from Nonprofits, and show who each official serves on People (#4353)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 6dc83dffd69b4495cadc2ad88b9c7dd032f93a1f
verdict: approve
---

# PR Review: fix(web_app): drop the pressure copy and broken filters from Nonprofits, and show who each official serves on People (#4353)

## Summary

Automated review (#648) for PR #4354 on `fix/4353-nonprofits-people-copy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/pages/Nonprofits.test.tsx`
- `web_app/src/pages/Nonprofits.tsx`
- `web_app/src/pages/PeopleFinder.tsx`
- `web_app/src/utils/nonprofitPlace.ts`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `6dc83dffd69b`.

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
