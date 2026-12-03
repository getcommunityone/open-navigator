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
