---
pr: 3815
branch: feat/2674-news-topic-coverage-flag
title: "feat(news): say when a topic's news is not tracked yet instead of showing 0"
author: claude (cloud worker 8, round 2)
reviewed_at: 2026-12-15
reviewer: claude (self-review against .claude/review-rubric.md)
verdict: approve
---

# PR Review: feat(news): say when a topic's news is not tracked yet instead of showing 0

## Summary

Refs #2674. The PR adds one optional field, `topic_tracked`, to `GET /api/news`, a `newsNotTracked` helper, and the
News card change. It touches no dbt, no warehouse and no owner-only merge item. Tagging every topic is a data run and
is left open on the issue.

## Scans

- **Secrets:** none.
- **Personal data:** none.
- **Destructive changes:** none.
- **Fabricated data:** none. This removes a misleading `0`. The card shows a dash and "Not tracked for this topic
  yet." only when the API says no story has ever carried the topic. When the flag is unknown (null, or an older API),
  the card keeps its old behaviour.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

Checked:
- The probe runs only when a topic is asked. It doesn't run when the mart is missing, because the
  `UndefinedTableError` path returns before it and leaves the flag null.
- The scope label is unchanged: the "not tracked" line names no place, because the topic has no news in any place.
- The new field is optional and additive in the TypeScript types, so the API Types check stays compatible.

## Nits
- `api.types.ts` isn't regenerated in this PR. CI regenerates it, and `news.ts` keeps its own interface.

## Checks
- `pytest tests/test_api_news.py`: 45 passed.
- `vitest HomeOutcomesScroller.test.tsx`: 37 passed.
- `tsc --noEmit`: clean.
