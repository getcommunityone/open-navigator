---
pr: 1651
issue: 946
verdict: approve-with-nits
---

# PR #1651 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/946-data-center-city-scope`, `Closes #946`.
- **Scans:** no secrets, no fabricated data, no personal data, no scraping. Test values are place names only.
- **Correctness:**
  - Every `ILIKE '%city%'` in the data center route modules is replaced by one shared helper that compares the whole normalized name, so "Jefferson" no longer matches "Jefferson County".
  - Values stay bound parameters; the regex literals in the SQL are constants.
  - The echoed `scope` carries `jurisdiction_type`, set once in a validator so every route reports it.
- **Tests:** the old `%city%` / `ILIKE` assertions were updated because they asserted the bug; new tests cover Jefferson (city vs county), Camden, Parish, and a guard that no module keeps `ILIKE`. Full suite 3767 passed, 79 skipped.
- **Docs:** `data-center-jobs.md` updated.

Nits (not blocking):
- The `regexp_replace` SQL was only checked as text against mocks, not on Postgres.
- `jurisdiction_type` is read from the name, not looked up; the issue's `jurisdiction_id`-preferred path and the frontend `chartScopeLabel` are left for a follow-up.
- `recorded_coverage.py` keeps a deliberate substring match.
