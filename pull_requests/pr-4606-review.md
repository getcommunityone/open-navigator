---
pr: 4606
branch: feat/4593-discover-eta
title: "feat(batch-jobs): Discover shows places per day, an honest ETA and a live Last activity (#4593)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 92ddf791ee93938bf4bf51fe5e81fee9004c3c7e
verdict: approve-with-nits
---

# PR Review

## Summary

Discover's row on the Batch jobs page gets a pace (places searched a day), an ETA for the places not searched yet,
per-place timing from the running log, and a Last activity that keeps moving when the day's YouTube searches are used up
(`site_checked_at` now counts, plus the running log time).

The independent review found one blocking problem, now fixed in 92ddf791e. With the quota out, the ETA divided today's
count since midnight Pacific by 24. Stamps keep landing after the quota runs out (places whose own website gives the
channel), and the 24-hour window always holds today's, so that basis could only understate the pace. At 10:58 CST it
showed about 644 days against 391 on the 24-hour basis. `discover_eta()` now uses `searched_24h / 24` in every case.
With the quota out, only the note changes, and it says searches resume after midnight Pacific. `eta_basis` is
`last_24h`, `done` or empty. The tests, the page wording (the " at today's rate" suffix is gone), the doc's example
(real 10:58 CST figures), the PR body figures and issue #4593 (a dated line in the body plus a comment, with the
original text kept) are all updated.

These nits were also applied in that commit:
- A state row's ETA note says it assumes the run comes back to that state.
- The Discover pace turns amber when the stage is stalled.
- Long ETAs read "3 days", not "3.0d".
- The `_discover_quota_out_today` docstring says it relies on the scraper's "search resumes" line.

## Checks

- pytest `tests/test_discover_eta_4593.py tests/test_discover_last_activity_770.py tests/test_api_batch_jobs.py tests/test_batch_job_*.py` (TEST_PG_DSN unset): 225 passed, 2 skipped.
- vitest `DiscoverPaceDetails.test.tsx`, `batchStagePace.test.ts`: 10 passed, 0 failed.
- `tsc --noEmit -p web_app`: exit 0.
- ruff: no new findings. `api/routes/batch_jobs.py` has 264 before and after, `discover_eta.py` has 0, and the test file has 1 before and after (an I001 that was already there).
- No response model changed, so `api.types.ts` was not regenerated.
- CI on 92ddf791e: PR conventions and Trusted author pass. Backend Tests, API Types, Documentation Build and Frontend Build were still pending when this was written.

## Rules

- **No fabricated data:** every figure comes from warehouse counts. With no search in the last 24 hours, the row shows no ETA ("—") and says why. The quota-out case no longer shows a pace that the data contradicts. The doc and test examples use the read-only 10:58 CST figures (84,415 left, 216 in 24 h, 131 today).
- **Privacy:** only government place names and counts are shown. No personal data is added to a served path.
- **Docs:** `web_docs/docs/development/batch-jobs-stage-counts.md` ("Discover: pace and ETA") is updated in the same PR. Identifiers are in backticks.
- **Operations:** no process was started or stopped, nothing was written to the database, and the API was not restarted.

## Nits

- The expanded row shows a `last_24h` ETA even when Discover isn't running. The collapsed label is gated on running. Consider gating the expanded row too, or adding "not running" to the note.
- `test_stage_report_counts_searches_per_window` and `test_optional_tables_use_the_same_stamps_4593` only grep the source. A `tests/db` case that stamps `channel_checked_at` on either side of midnight Pacific and of `now() - 24h` would test the window SQL itself.
- A saved copy (`from_saved`) keeps the quota-out note it was saved with until a new count lands. The impact is low, because the page marks the copy as saved.
- The branch is behind origin/main. `git merge-tree` showed no conflicts at the earlier review.
