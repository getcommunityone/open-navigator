---
pr: 1571
branch: fix/1570-report-error-noise
title: "fix(llm): stop stamping report errors for reports that were never tried"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: python-packages-specialist subagent (read-only) and coordinator
head_sha: 753bec29c7e700f4b3f8a521b11e563282a36ffd
verdict: approve-with-nits
---

# PR Review: fix(llm): stop stamping report errors for reports that were never tried

## Summary
The transcript-policy pipeline stamped a report error for every Part 1-only run, on the light tier even for full runs. It also stamped one when Part 2 was skipped because Part 1 JSON was invalid, a failure the analysis column already records. Together these were about 16k false rows on the Batch Job Status failures page. This PR stamps a report only when one was attempted, and only on the run's own tier. It also adds a dry-run-by-default package CLI that clears exactly those two messages. On the local warehouse, Reports light dropped from 11,100 to 137, and every one of the 137 is a real provider error. No caller depends on the removed stamps. Verdict: approve-with-nits; the two nits are minor test/follow-up items.

## Scope of Change
- Files changed: 4 (+223 / -12, excluding this review file)
- Areas touched: packages (llm), web_docs
- Commits:
  - f1b9f199 fix(llm): stop stamping report errors for reports that were never tried (#1570)
  - 753bec29 style(llm): ruff fixes on the report-noise cleanup (#1570)
- Range reviewed: `origin/main..753bec29`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | ✅ success |
| Frontend Build | ✅ success |
| Documentation Build | ✅ success |
| Backend Tests (Python) | ⏳ in progress at review time |
| API Types | ⏳ in progress at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, DSNs or `.env` content; the CLI reads the DSN from the existing resolver.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/src/` change.
- **Personal data / privacy:** clean. The CLI touches only pipeline status strings.
- **Destructive or bulky data changes:** the new CLI bulk-`UPDATE`s two status columns on `bronze.bronze_event_youtube`, outside dbt. It deletes no rows and sets a column to `NULL` only where the value exactly matches one of two noise messages. These columns are written by the Python pipeline, not by dbt. Before the local run, the 16,120 affected rows were backed up to CSV. Rated a note, not blocking.

## Strengths
- The fix is made where the bad stamps are written (`save_transcript_policy_output` and the Part 2 skip branch), not by filtering the display.
- The remaining stamp passes `tier=tier`, so full runs no longer write into light columns.
- The cleanup is narrow: an exact-match allow-list, column names taken from a constant, values bound as parameters, one commit for both columns, and a dry run by default.
- A docs section in `batch-failure-reasons.md` records what a report error means from now on.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py:~655`: Part 1-only runs still write the `# Report unavailable` placeholder `.md`. `backfill_policy_event_stamps.py:~111-116` stamps `report_at` from any report file's mtime, so a backfill run would count the placeholder as a report. Verified by reading both. This behaviour predates the PR and the PR doesn't make it worse. Filed as #1572.
- `packages/llm/tests/test_report_event_noise.py`: the cleanup tests use a fake cursor. They check the SQL shape and parameters, but not that a row with a different message survives. The exact-match guarantee rests on the `btrim(col) = ANY(%s)` clause. The local dry run and apply matched the expected counts (10,963 / 5,177), which supports it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/1570-…`, `Closes #1570`, issue has all four parts; follow-up #1572 filed |
| Conventional Commits | ✅ | Both commits, with co-author trailer |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `python -m llm.gemini.clear_report_error_noise`; nothing in `scripts/` |
| dbt for transformations | ✅ | No transformation logic; status-column maintenance on pipeline-owned columns |
| Naming / Keys / Calendar years | n/a | No models |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | Section added to `web_docs/docs/development/batch-failure-reasons.md` |
| Telemetry and logging | ✅ | CLI logs with `loguru` |
| Tests | ✅ | 4 stamp tests fail on the old code (by trace: old code stamped `ok=False` / omitted `tier`) |
| Shared libraries | ✅ | `pytest packages/llm/tests` 475 passed; no `api/` caller of the changed functions (grep) |

## Test Coverage
- New: `packages/llm/tests/test_report_event_noise.py`, 6 tests. Part 1-only runs on light and full write no report stamp. An inline report is stamped on its own tier. A Part 2 skip writes no report error. The cleanup's dry-run and apply SQL are covered.
- Ran locally: `pytest packages/llm/tests` (475 passed); `ruff check` on the new files (clean). `meeting_transcript_policy.py` has 99 pre-existing ruff findings before and after the change.
- Live check: on the local warehouse, `failure_reasons(stage="reports_light")` returns 137 and `reports_full` returns 1.

## Verdict
**approve-with-nits.** Merge once Backend Tests and API Types are green. The nits are tracked (#1572) or optional.
