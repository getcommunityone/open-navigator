---
pr: 3803
branch: fix/3788-transcript-job-channel-gate
title: "fix(scrapers): transcript job skips videos of gated YouTube channels"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve-with-nits
---

# PR Review: fix(scrapers): transcript job skips videos of gated YouTube channels

## Summary
The captions step (`backfill_jurisdiction_transcripts.fetch_pending_videos`) now leaves out videos whose channel is
gated by the classifier (`is_junk` true or `is_government` false), the same rule as `int_youtube_gated_channel`
(#1771) and the catalog's stored source. The clause sits inside the inner query, before the per-place `LIMIT`, and adds
no placeholders, so existing parameter order is unchanged. Unscored channels and videos with a null `channel_id` are
still fetched (`NOT EXISTS` with a null comparison keeps the row). It covers one of four Done-when lines of #3788,
so the PR says `Refs`. Approve with nits.

## Scope of Change
- Files changed: 3 (+~110 / -0, plus this review)
- Areas touched: packages (scrapers), web_docs
- Commits: b991270 fix(scrapers): transcript job skips videos of gated YouTube channels
- Range reviewed: `origin/main..b991270`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | re-running (the first run was cancelled by the review-bot push) |
| PR conventions | queued |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served path touched).
- Personal data / privacy: clean. Fewer fetches, no new collection.
- Destructive data changes: clean. Read-only filter; nothing deleted from bronze.

## Strengths
- Reuses the single gate rule, with comments that point at both other copies.
- The filter runs before the cap, so `--newest N` still yields up to N videos that pass.
- Has an opt-out flag (`--include-gated-channels`), and `--video-id` stays unfiltered for hand checks.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `backfill_jurisdiction_transcripts.py`, `fetch_pending_videos`: the run doesn't log how many videos the gate left
  out, so an operator can't see from the log that a place was skipped for this reason. A count would need a second
  query, so it's left for when the batch status reports per-place skips.
- The gate is now written in three places in Python (this module, `catalog_channels`, `analyze_backlog`, which tests
  `is_junk` only). A shared constant would keep them in step.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3788-…`; `Refs #3788`; the issue has all four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | change and test in `packages/scrapers` |
| dbt for transformations | ✅ | an ingestion selection filter, not a transformation |
| Docs | ✅ | `youtube-junk-channel-gate.md` updated |
| Telemetry and logging | ✅ | loguru, unchanged |
| Tests | ✅ | new test fails without the clause |
| Shared libraries | ✅ | scrapers tests for the module and the root `--days` test run |

## Test Coverage
`packages/scrapers/tests/test_backfill_transcripts_channel_gate_3788.py` (4 tests),
`packages/scrapers/tests/test_backfill_vpn_stop.py`, and `tests/test_batch_job_days_window_2988.py`: 21 passed
locally on Python 3.11 with the CI install set. Not run against the warehouse: the query wasn't executed on real
Postgres from the cloud session.

## Verdict
approve-with-nits. Merge once the required checks are green.
