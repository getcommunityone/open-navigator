---
pr: 1649
issue: 1626
verdict: approve-with-nits
---

# PR #1649 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/1626-stats-fallback-no-fabricated-counts`, `Closes #1626`.
- **Scans:** no secrets, no personal data. The fabricated constants are removed; no literal counts remain in `api/routes/stats.py`.
- **Tests:** two new tests fail on the old code and pass now; full suite 3759 passed, 79 skipped.
- **Docs:** `web_docs/docs/development/api-logging-errors.md` records the 503.
- **Nit:** the web tiles' "—" rendering on a 503 is not verified (TypeScript not run here), and `OpenSource.tsx` and `Developers.tsx` still carry hard-coded 925 / 43,726 copy; both want follow-up issues.

## Agent review update 2026-12-03 (blockers found and fixed)

A manual review found two problems the automated pass missed. Both are fixed in a follow-up commit at the owner's request ("finish the open items"):

1. **The 503 never fired on a real outage.** `calculate_stats_from_db` caught every exception and fell back to `calculate_stats()`, which also caught its own errors and returned zero counts. With Postgres down, `/api/stats` returned 200 with all zeros, cached for an hour. The tests passed only because they patched `calculate_stats_from_db`. **Fix:** both now raise `StatsUnavailableError` (the route returns 503). The legitimate fallback to live counts when the rollup row is missing is kept. New test `test_real_db_outage_returns_503_not_zero_counts` makes `psycopg2.connect` fail and asserts 503 for national, state and city scope.
2. **Invented values remained in the success path:** `'grant_opportunities': '1,000s'`, `'churches'` = 10% of nonprofits or the constant 4,372, `'County (TBD)'` and `'<city> School District'`. **Fix:** the two counts are `None`, and the breakdown lists only names actually known (no invented county or school district). New test `test_no_invented_values_remain_in_stats_source`.

13/13 stats tests pass; ruff findings in the touched files go from 38 to 36. Note: the same agent wrote the fix and this update.

Verdict stays **approve-with-nits** now that the blockers are fixed. Not done here: the frontend tiles showing "—" on a 503 (the issue's last Done-when line); track that separately if needed.
