---
pr: 5762
issue: 5760
branch: fix/5760-agenda-listed-twice
title: "fix(dbt): a town's list shows a recorded meeting once, not again as its agenda"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (self-review)
head_sha: fb32e469190d458aedaf091fcf962763bb43e40f
verdict: approve-with-nits
---

## Summary
`place_platform_meeting` leaves out a platform row whose agenda or minutes are already on a listed recording's own page.

## Scope of Change
The model, its dbt test, the db test with a new case, and `whats-new-recent-meetings.md`. No column or key changes.

## Findings
- 🔴 None.
- 🟡 The build's one failing test is outside this change: `int_meeting_document_tail_chunk` has 5 rows older than the rebuilt documents. It wasn't rebuilt here; the next agenda rebuild includes it.
- 🔵 The model now waits for `meeting_official_document`, so it builds later in a full run.

## Rules checked
- Built on the local warehouse, 2026-12-30 6:08 PM Central. `assert_place_platform_meeting_not_a_listed_meeting` passes (1,308 rows before), as do the one-per-body-day test and the keys.
- A separate query finds 0 rows still listed twice. Charleston's three boards on January 27, 2026 all stay.
- `pytest tests/db/test_platform_meeting_key_5716.py` with a throwaway database: 7 passed, one of them new.
- Nothing is removed from bronze: the rows are only left out of this list.
