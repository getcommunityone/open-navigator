---
pr: 2878
issue: 2869
verdict: approve-with-nits
---

# PR #2878 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2869-data-requests-dates`, `Closes #2869`; the issue has all four parts.
- **Scans:** no secrets, no personal data, no data changes.
- **Fabricated data:** none. Every new field is read from the issue table, and an unknown or unreal date (for example `2027-02-30`, or words) is `null` and shows "—". This is tested.
- **Correctness:**
  - Pydantic copies the `related: list[int] = []` default per instance, so there is no shared-default bug.
  - The new fields have defaults, so the cached response and older issues still parse.
  - The overdue check compares ISO strings with the local `YYYY-MM-DD`, which is correct for that format. It applies only to open issues, and for expected replies only to sent or replied ones.
  - The `?kind=` filter ignores unknown values.
- **Contract:** the API types were regenerated, and the docs page was updated in the same PR.
- **Nits:**
  - ESLint `react-refresh/only-export-components` warns twice, because the page exports `DayCell`, `filterByKind` and `KIND_LABEL` for the test. These are warnings only; moving them to a small module later would clear them.
  - Not checked in a browser (admin-only).

No blocking findings.
