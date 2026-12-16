---
pr: 3885
issue: 2945
verdict: approve
---

# PR #3885 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2945-free-medicine-api`, `Refs #2945` (API slice); the issue has all four parts.
- **Scans:** no secrets, no fabricated data (`company_name` is null rather than guessed; a missing amount stays null), no personal data (grantees are not served; grantors are foundations).
- **Data rules:** reads `public` only; `tax_year` serialised as a string; amounts never mixed with cash grants (separate mart, separate route, `how_valued` text).
- **Correctness:**
  - `max(max(dbt_loaded_at)) OVER ()` is evaluated before `LIMIT`, so `as_of` is the newest build among the filtered lines.
  - Grouping by EIN and tax year matches the contract's per-program, per-year items.
  - Missing relation → `available: false`; other errors → 503 (same pattern as `health_center_points`).
  - Mounted in both `api/main.py` and `api/app.py`.
- **Verification:** 6 tests pass; ruff clean.
- **Docs:** `company-funding.md` documents the route and what it leaves out.

No blocking findings.
