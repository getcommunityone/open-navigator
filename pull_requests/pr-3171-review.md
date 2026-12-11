---
pr: 3171
issue: 3167
branch: fix/3167-place-reading-no-vote-only
title: "fix(dbt): topic_place_reading drops votes on topics with no questions"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(dbt): topic_place_reading drops votes on topics with no questions

## Summary

The `vote` CTE in `topic_place_reading.sql` now keeps only topics in `topic_question`, the same filter `discussed`
already had. A vote on an item of Local taxation (no questions) can no longer make an `all` row whose `meetings_read`
reads as measured. A dbt `relationships` test (`topic_id` -> `topic_question.topic_id`) asserts the invariant, and the
ODCS contract was regenerated to match. The decision and its evidence are in `meeting-reading-tables.md`.

## Scope of Change

`topic_place_reading.sql` (+4/-1, filter and header), `_schema_meeting_reading.yml` (description and relationships
test), `contracts/topic_place_reading.odcs.yaml` (generated), the doc page, and a new seeded-Postgres test.

## CI Status

Not waited on (nightly self-patch). Local runs: new db test red before the fix, green after. `tests/db` 69 passed.
Full backend 5,897 passed, 97 skipped (the two ODCS/ODPS staleness failures were fixed by the regenerated contract).
`packages/datamodels/tests` 38 passed.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. The test uses synthetic rows only (one AL city, made-up video ids), and nothing is served from them. Dropping rows
from a mart is a rebuild, not a data deletion: the votes remain in `meeting_reading_vote`.

## Strengths

- The test renders the model's own SQL rather than copying it, and proves both sides: the unasked topic loses its row,
  and the asked topic keeps its `all` row with `votes_passed` and `meetings_read`.
- No downstream dbt model refs `topic_place_reading`. The API route already returned empty for topics with no
  questions, so the change in served behaviour is limited to dropping the orphan rows.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. `dbt build`/`dbt test` was not run here. The new relationships test is error-severity. The `side` CTE still
   falls back to a slug's prefix topic when no topic asks that slug. If such a slug's prefix topic also had no questions,
   the test would fail the build (the model header says no such slug exists today). Run
   `dbt build --select topic_place_reading` on the next local rebuild to confirm.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Status |
|---|---|
| Issue first | Pass: branch `fix/3167-...`, `Closes #3167`, the issue has all four parts |
| Conventional Commits | Pass, with trailers |
| No fabricated data | Pass |
| New Python in `packages/` | N/A (test only) |
| dbt for transformations | Pass (the filter is in the dbt model) |
| Naming / Keys | Unchanged PK and FKs; new relationships test added |
| Docs | Pass: `meeting-reading-tables.md` updated |
| Tests | Pass: a regression test that failed before the fix |
| Shared libraries | `packages/datamodels` contract regenerated; its tests pass |

## Test Coverage

`tests/db/test_topic_place_reading_question_topics_3167.py` (seeded Postgres) covers the vote filter. The dbt
relationships test covers the invariant on real data once dbt runs.

## Verdict

**approve-with-nits**

## Coordinator review (overnight loop, 2026-12-11 03:5x CST)

Handed to this session by "Jev meeting topic screening" (split agreed 03:05). Required checks green on the previous head; bot verdict approve-with-nits. Read the diff: the vote CTE keeps only topic_ids in topic_question, so a vote alone on an unasked topic (Local taxation) no longer makes a row whose meetings_read reads as measured; the new relationships test proves every row's topic_id is in topic_question. The ODCS foreign key to topic_question.topic_id is documentation only (that column is not unique, so no Postgres constraint is declared, correctly). After merge this session rebuilds only topic_place_reading by name and runs its tests, including topic_place_reading_meetings_read_lte_found.

Coordinator verdict: approve-with-nits.
