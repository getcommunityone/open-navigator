---
pr: 3247
branch: fix/3175-story-headline-canonical-city
title: "fix(stories): Data Center story share label uses the canonical city like the scope label (#3175)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: eed02fbc394ff788f42640f7104a86b51ae8bc70
verdict: approve
---

# PR Review: fix(stories): Data Center story share label uses the canonical city like the scope label (#3175)

## Summary

Automated review (#648) for PR #3247 on `fix/3175-story-headline-canonical-city`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/storyHeadlineCity.test.ts`

## CI Status

See the PR checks on `eed02fbc394f`.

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

## Coordinator review

- Read the one-line change. `sharePlaceLabel` now gets `scope.cityLabel || scope.city`, which is the same canonical-city fallback the scope label uses (#2175). Before the response arrives, `cityLabel` is empty, so the typed city still shows. Queries and URLs are unchanged.
- I checked what the agent found: the other place strings already go through `storyScopeLabel` or `cityName` after PR #3168. That leaves only the loading placeholders on the typed city, which is what the issue asks for.
- The test covers lowercase typed input before and after the response, and checks that the query city is unchanged. 1797/1797 vitest tests pass, and `tsc` is clean.

Verdict: approve.
