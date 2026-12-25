---
pr: 5151
issue: 2564
verdict: approve-with-nits
---

# PR #5151 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2564-hospital-structure`, `Refs #2564` (one part of a larger issue; the fetch is still to run). The issue has all four parts.
- **Scans:** no secrets, no fabricated data (the mart is empty until the fetch runs, never filled with stand-ins), no personal data, no deletes.
- **Correctness:** the mart copies `data_center_site_structure`'s rule (contains the point, else nearest of 20,000 sq ft or more within 100 m, never Residential). It joins `care_location` (kind `hospital`) to the candidates on `'hifld:' || id`, matching how `care_location` builds its key. PK and FK to `care_location`, plus `state_code` and `state`. The staging view is empty, not missing, when the bronze table is absent. `dbt parse` passes and the ODCS contract was regenerated.
- **Docs:** `citations.md` and `data-center-sites.md` updated.

No blocking findings.

## Nits
- No model was built, because the bronze table doesn't exist until the hospital fetch runs (C: below the 20 GB floor). Build `hospital_structure` after the fetch.
