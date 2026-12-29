---
pr: 5400
branch: perf/1364-topic-passage-window-rescue
title: "perf(topics): scope topic_passage to 12-month window and refine named-in-meeting matching (#1364)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: perf(topics): scope topic_passage to 12-month window and refine named-in-meeting matching (#1364)

## Summary
Rescues the clean `#1364` implementation onto `origin/main` (`d9eabacde`). Scopes `topic_passage` and `topic_passage_sync()` to `var('topic_passage_months', 12)` months (keeping ~2M rows / ~2 GB instead of ~8.4M / ~8 GB), materializes the regex split step (`offset 0`) so it runs once per link rather than once per passage, adds `int_topic_organization__name_candidate.sql`, masks home addresses and private names in stored quotes while excluding first-person quotes on sensitive topics, and adds throwaway-Postgres DB tests.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Rebuilding `gold.topic_passage` on the warehouse waits for the owner's next scheduled/approved dbt run; no live warehouse mutation ran in this PR.

## Verification
- `pytest -q tests/db/test_named_in_meeting_1364.py` → `3 passed` (throwaway Postgres, 0 skipped).
- `ruff check tests/db/test_named_in_meeting_1364.py` → `All checks passed!`.
- `dbt compile --profiles-dir ... --select topic_passage int_topic_organization__name_candidate int_topic_organization__named_in_meeting` → exit `0`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (strengthens privacy by masking addresses/private names and excluding first-person quotes on sensitive topics).
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
