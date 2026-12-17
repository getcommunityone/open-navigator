---
pr: 4123
branch: perf/4056-websites-build-time
title: "perf(dbt): int_jurisdiction_websites splits names into words only for names that already match"
issue: 4056
reviewed_at: 2026-12-16
head_sha: 8ebedfb089f5fcfb9621d334569859c21d56e20e
verdict: approve-with-nits
---

# Review of PR #4123

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found. The model's columns and grain are unchanged.

## 🔵 Nits
- SQL doesn't promise to check an `AND` from left to right. Postgres 16 keeps the written order inside an `OR` branch, as here, and the timing shows it. A later version could reorder it; the result would be the same, only slower.
- The time inside a full rebuild isn't known until the next one.

## Checks
- Old and new query on the local warehouse: the same 100,600 rows apart from the `now()` stamp. Full output in 35 seconds instead of 318.
- Website tests: 157 passed.
