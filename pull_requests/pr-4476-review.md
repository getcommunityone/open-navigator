---
pr: 4476
branch: cursor/fix-2620-keyword-scan-log-80af
title: "fix(dbt): scan keyword topics from a video log, not created_at watermark (#2620)"
author: cursor
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): scan keyword topics from a video log, not created_at watermark (#2620)

## Summary

Replaces the `max(doc_created_at)` watermark on `int_transcript_keyword_topic` with a video scan log
(`int_transcript_keyword_scan`) so backfilled transcripts with older `created_at` are tagged. Zero-match videos are
logged so they are not re-scanned every night. Fixture tests cover backfill, re-fetch, and zero-match cases (10 passed
locally). First warehouse build after merge re-scans every transcript — held for the owner (`hold: dbt rebuild`).
Verdict: approve-with-nits; do not merge without human APPROVE (owner hold on this overnight run).

## Scope of Change

- Files changed: 15 (+479 / -28)
- Areas touched: dbt_project / web_docs / tests / ci (conventions cherry-pick) / agents (nightly command)
- Commits:
  - `81700a62e` chore(ci): accept Cursor cloud agent branch names in PR conventions
  - `2c3b99dca` fix(dbt): scan transcripts the keyword scan log doesn't hold, not just newer created_at (#2620)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time (subscribe and babysit) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in a served path: clean (dbt/tests/docs only)
- Personal data: clean
- Destructive / bulky data: clean in-repo; warehouse rebuild is owner-held and not run here
- Nonprofit / privacy scrapers: n/a

## Strengths

- Matches the #2620 contract: scan log grain `(video_id, topic_keyword_hash)`, PK on both, `scanned_at`
- Correctly logs videos with no topic match (the old watermark could not)
- Keeps leg 2 (changed topics) and the per-topic scan log from #2660
- Regression fixtures for the exact failure mode (old `created_at` backfill)
- Docs and nightly step updated so operators know the new order

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None that block merge of the code. The empty-log first run is a full re-scan by design; keep `hold: dbt rebuild`
until the owner runs it and the source-year assert is green.

### 🔵 Nits / suggestions (Minor)

1. `topic_keyword_hash` on the video log is a vocabulary fingerprint (md5 of all topic hashes), not one row per
   topic. That matches the spirit of the contract without tens of millions of rows; say so next to the Contract on
   the issue with a dated line if the owner expected per-topic rows.
2. Race if `event_documents` changes between the topic model and the scan-log model in one run: documented; nightly
   builds `event_documents` earlier, so leave as-is unless EXPLAIN on the warehouse shows a problem.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #2620; four parts present; cloud branch name allowed by conventions cherry-pick |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in packages/ | n/a | test-only Python under `tests/db/` |
| dbt for transformations | yes | |
| Naming / keys | yes | PK declared; intermediate not `public` |
| Calendar years | yes | year cast in the source-year assert |
| Docs | yes | governed pages updated |
| Tests | yes | dbt asserts + fixture suite |

## Test Coverage

- Ran: `REQUIRE_DB_TESTS=1 .venv/bin/python -m pytest tests/db/test_keyword_topic_incremental_2510.py` → 10 passed
- Not run: warehouse `dbt build` of the two models (held); `dbt test` of the new asserts on real data

## Verdict

**approve-with-nits.** Merge only after human APPROVE on this overnight run, and keep the dbt rebuild hold until the
owner clears it.
