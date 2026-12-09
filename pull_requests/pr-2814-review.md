---
pr: 2814
branch: fix/2813-street-outline-visible
title: "fix(map): amber building outlines on the street drill, and a site click opens its card"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 3b86ab8138c87ef4ef8ad8febb19dbd5b0d8297e
verdict: approve
---

# PR Review: fix(map): amber building outlines on the street drill, and a site click opens its card

## Summary

Automated review (#648) for PR #2814 on `fix/2813-street-outline-visible`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/SiteCard.aboveOpen.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/siteStreet.test.ts`
- `web_app/src/components/stance/siteStreet.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `3b86ab8138c8`.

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
