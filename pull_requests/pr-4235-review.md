---
pr: 4235
branch: fix/4228-find-channels-progress
title: "fix(batch-jobs): show real Discover progress and stop runs started outside the page"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring agent (no separate reviewer)
head_sha: 00208488b4d80489a4bb5d208f758fa43dfbdd91
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): show real Discover progress and stop runs started outside the page

## Summary

The Discover row counts a place once we hold a meeting video for it or know its channel, and splits the rest into
searched with nothing found and not searched yet. Stop now reaches a run started outside the page, and a running Discover
says when the day's YouTube searches are used up. Nothing blocking was found. The author wrote this review, so it isn't
an independent read.

## Scope of Change

- 15 files besides this review. Areas: api / web_app / web_docs / tests.

## CI Status

See the PR's Checks tab; the four required checks must be green on the latest commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Every count is queried. A report saved before the split shows only the count it has.
- Personal data and privacy: clean. Places only.
- Destructive or bulky data changes: none. Stop ends processes and writes one exit record; no data is deleted.

## Strengths

- The row and the list behind it share one definition of "has a video", and a test holds their totals equal.
- Stop signals only the processes writing the step's own log, never a process group or the API. A job that is still
  finishing isn't reported as stopped.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None open.

### 🔵 Nits / suggestions (Minor)

- An outside run of `all` or `each` has no Stop button on a stage row; those are normally started from the page.
- The Stop request can take up to 10 seconds while it waits for the job to end.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4228, with a dated correction of its 5,722 figure |
| No fabricated data | Yes | |
| dbt for transformations | Yes | Status counts only, read when the page loads |
| API types | Yes | Regenerated |
| Docs | Yes | `batch-jobs-stage-counts.md`, `batch-load-tab.md` |

## Test Coverage

- `tests/db/test_discover_all_gov_types_3072.py`: held videos count without a dbt build, agenda-only meetings don't, the
  three counts sum to the total, and the list matches the row.
- `tests/test_batch_job_stop_outside_4228.py`: real processes are stopped, left alone or reported as still finishing; the
  API never signals itself; the searches-used-up note.
- Not tested in a browser before merge. Read-only checks against the local warehouse and the live run's log gave the
  expected counts and note.

## Verdict

**approve-with-nits**
