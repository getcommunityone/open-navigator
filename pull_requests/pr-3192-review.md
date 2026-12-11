---
pr: 3192
branch: test/1722-story-nav-scroll-checks
title: "test(stories): story-nav and story-scroll checks follow the current story (#1722)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: d768f15d68d544d499e6d32bfa6f7a30100dcdd4
verdict: approve
---

# PR Review: test(stories): story-nav and story-scroll checks follow the current story (#1722)

## Summary

Automated review (#648) for PR #3192 on `test/1722-story-nav-scroll-checks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/story-nav.check.mjs`
- `web_app/e2e/story-scroll.check.mjs`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `d768f15d68d5`.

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

## Coordinator review (overnight loop, 2026-12-11 05:3x CST)

Read the diff: only the two e2e checks and the guide change; no app code. Each fix follows a documented app change (cover removed in #1282, guns unpublished, phone overflow behind More from useScreenFit, place picked in the headline dialog). The re-press on ArrowRight fires only when the live screen did not move, so it cannot hide a real skip of more than zero screens. Re-ran story-scroll from this branch against the local dev server: all four ok lines. Nit: story-nav takes 2-3 minutes; fine for a manual check.

Coordinator verdict: approve.
