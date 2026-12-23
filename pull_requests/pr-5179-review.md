---
pr: 5179
branch: fix/5155-place-counts-follow-topic-meeting
title: "fix(topics): count a place's found meetings from the nightly topic_meeting table"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: ce66b57d29355bcceb21c62a0865614fca47ccf7
verdict: approve
---

# PR Review: count a place's found meetings from the nightly topic_meeting table

## Summary

Closes #5155. The question maps' `meetings_found` now comes from `topic_meeting`, the table the state and national totals
count, instead of `topic_place_meeting`, which no scheduled job rebuilds. This review was written by the session that
wrote the change.

## Scope of change

API SQL (`_FOUND_PLACES`), the nightly job's model list and test exclusions, one dbt test, one selector, docs and tests.

## Evidence

- Local warehouse, 2026-12-23: 29,981 of 88,788 counts in the old table differ from the record. For two topics, nationally
  and in Alabama, the new counts are higher than the old and below the state totals. About 0.2 s nationally.
- The rewritten dbt test's SQL returns no rows on the local warehouse, for every topic.
- `tests/db/test_found_places_from_topic_meeting_5155.py`: 3 passed on a throwaway Postgres (wrong-state, undrawable and
  unattributed meetings are left out; the scope filter; the larger of the live and the read count).
- `test_topic_nightly_4582.py`: 33 passed. The API reading tests pass.

## Checks

- **Protected tables:** none released or rebuilt. `meeting_video_jurisdiction` isn't tagged, and no foreign key points at
  it. A trial select kept 279,215 of 279,566 rows, added 6,319 and changed the government of 2,272.
- **Fabricated data, privacy, neutrality:** counts of public meetings per government only.
- **Docs:** `nightly-rebuild-guard.md` says which fix was chosen.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `greatest()` keeps a reading's older, higher `meetings_discussed` until `topic_place_reading` is next rebuilt (182 of
  3,006 places on 2026-12-23). Part of that is by design: it also counts meetings only the full read found.

## Verdict

**approve**
