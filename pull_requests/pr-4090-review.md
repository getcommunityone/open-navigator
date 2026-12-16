---
pr: 4090
branch: fix/4089-source-load-dates
title: "fix(batch-jobs): show when each data source was last loaded, for every source we load"
issue: 4089
reviewed_at: 2026-12-16
head_sha: 9ef696d948642db6501fe4ffdd416af4ceaa9dc2
verdict: approve-with-nits
---

# Review of PR #4090

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found. The page shows table names, counts and dates only, to admins only. The new database reads are read-only.

## 🔵 Nits
- A table that is being loaded can show a count a few minutes old, because it isn't read again straight away.
- `api.types.ts` was edited by hand to match the API; the API Types check regenerates it.
- The 56 added sources have no docs link yet.

## Checks
- `pytest` (registry, table stats, sources route, refresh gates): 71 passed.
- `vitest` (batch panel, loading kit, sign-in list): 81 passed. `tsc` and `eslint`: clean.
- Read-only run on the local warehouse: every listed table has a row count and a load date. First read 150 seconds, later visits 0.06 seconds.
- The panel was opened in a browser with that real data and a stand-in admin sign-in: 61 rows, 5 Refresh buttons, dates in line with their counts.
