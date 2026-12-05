---
pr: 1831
branch: fix/1800-chips-all-topics
title: "fix(header): the topic row ranks every topic by 2026 national meetings, not only the rising ones"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve
---

# PR Review: fix(header): the topic row ranks every topic by 2026 national meetings, not only the rising ones

## Summary

Refs #1800. The header row was ranked by national meetings, but only over the topics the old rule picked as rising or heated. Property ownership and Police matters, the two largest topics, were therefore missing from it.

The row is now built from every topic. The other uses of that ranking are unchanged: Browse all topics and the home hero picker still use `buildHotPills`.

## Checks

- Tests were written first, watched failing, then passing.
- `npx tsc --noEmit` clean.
- `npx vitest run src/utils/hotTopics.test.ts src/components`: 302 tests pass.
- eslint clean.
- The four required checks re-run on the head commit.

## Scans

All four clean. No served figure is invented: the counts come from `/api/topics/yoy`.

## Findings

None blocking or important.

Nit: topics with no story are drawn with a "+" and link to search, as before. More of them now appear in the row.

## Verdict

approve.
