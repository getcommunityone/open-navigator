---
pr: 3150
branch: feat/2812-street-label-collisions
title: "feat(map): keep data center names from overlapping on the street drill (#2812)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: fee2ef10b73732efd4009d3c91ff6317fffdf91f
verdict: approve
---

# PR Review: feat(map): keep data center names from overlapping on the street drill (#2812)

## Summary

Automated review (#648) for PR #3150 on `feat/2812-street-label-collisions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/siteStreet.test.ts`
- `web_app/src/components/stance/siteStreet.ts`
- `web_app/src/index.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `fee2ef10b737`.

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
