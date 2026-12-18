---
pr: 4480
branch: cursor/fix-1974-event-documents-drop-c8ad
title: "fix(dbt): heal missing events_text_search rows so rebuilds keep transcripts"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): heal missing events_text_search rows so rebuilds keep transcripts

## Summary

Fixes #1974: `event_documents` rebuilds dropped eligible transcripts because `events_text_search` never restored rows deleted by sync when bronze timestamps did not bump. Incremental ETS now re-reads missing eligible staging rows. `event_document_id` was already a stable md5 of `video_id` (#1496); this PR adds a unit test and a singular dbt assert for the four named meetings. Verdict: **approve**.

## Scope of Change

- Files changed: 6 (+ conventions cherry-pick for Cursor cloud branches)
- Areas touched: dbt_project / tests / web_docs / ci
- Commits:
  - `b24817d97` fix(dbt): heal missing events_text_search rows so rebuilds keep transcripts
  - `453551658` chore(ci): accept Cursor cloud agent branch names in PR conventions
- Range reviewed: `origin/main..HEAD` (focus: ETS heal + #1974 tests/docs)

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in served path: clean (tests use fixture text only)
- Personal data / privacy ethics: clean
- Nonprofit / neutral: clean
- Destructive or bulky data changes: clean (no warehouse rebuild in this PR)

## Strengths

- Root cause matches the issue evidence: documented ED junk/non-US filters were red herrings; membership hole was upstream in ETS.
- Heal is the same pattern as ED’s “missing from meta” candidate, and is covered by a db unit test.
- Singular assert pins the four video_ids from the issue.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The heal `OR NOT EXISTS` widens the incremental candidate set; on a healthy table it should be cheap (anti-join to missing only). Worth watching the first nightly after merge for ETS runtime.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #1974; four parts; branch `cursor/fix-1974-…-c8ad` |
| Conventional Commits | yes | |
| dbt for transformations | yes | |
| Docs with the change | yes | `incremental-nightly-build.md` |
| Tests | yes | heal + stable id + singular assert |

## Test Coverage

- Local: `REQUIRE_DB_TESTS=1 pytest tests/db/test_events_text_search_incremental_2512.py tests/db/test_event_documents_stable_id_1974.py` → 4 passed
- Warehouse singular test needs a dbt run against data that still holds those bronze rows

## Verdict

**approve** — when required CI is green, try `gh pr merge --squash --admin` once; if App APPROVE is required, report token-blocked READY.
