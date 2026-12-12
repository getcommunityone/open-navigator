---
pr: 3407
branch: fix/3406-map-first-paint
title: "fix(home): a map draws its outline and county lines first, and the topic read routes keep their answer a minute"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 0b2403499234a425279949c0d2288a4cf15c35c3
verdict: approve
---

# PR Review: fix(home): a map draws its outline and county lines first, and the topic read routes keep their answer a minute

## Summary

Automated review (#648) for PR #3407 on `fix/3406-map-first-paint`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `api/routes/topic_question_readings.py`
- `api/ttl_cache.py`
- `tests/test_api_topic_outcomes.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/MapSkeleton.css`
- `web_app/src/components/stance/MapSkeleton.test.tsx`
- `web_app/src/components/stance/MapSkeleton.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `0b2403499234`.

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

## Agent review, 2026-12-12

Verdict: **approve-with-nits**.

- First paint (Georgia, 1366×768): the state outline and county lines draw in the no-data colour, with "Loading Georgia's meetings…". No flat grey box, and no numbers, caption or legend while loading (CLAUDE.md "No Fabricated Data").
- The cause was the readings, not the geometry: `HomeShapeMap` returned the skeleton while `stanceLoading` was true. The skeleton now draws the real shapes.
- `api/ttl_cache.py` is a 60 s in-process cache with in-flight dedupe. Keys hold every query param of both routes (`topic`, `state`, `question`; `topic`, `state`, `city`). Errors aren't cached and the map is bounded to 512 entries. Response fields are unchanged.
- Main (#3402, the popup) merged in cleanly. This PR doesn't touch the popup code.
- Tests: tsc is clean. vitest `src/components/home`: 391 pass. pytest on the two route test files: 34 pass, 4 skipped, with a cache-clear fixture.

Nits (not blocking):
- The before/after timing rows aren't like for like on repeats: "before" busted the cache, "after" repeated the URL. The cold first call costs about the same either way. The gain is on repeat and concurrent calls.
- No first-paint screenshot for AL or the national map.
- The real speed work is #3408: stop waiting on the national read, shrink `site-points` and `meeting-mentions`, and run the `/outcomes` queries concurrently.
