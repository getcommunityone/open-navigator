---
pr: 2112
branch: fix/2111-current-version-most-read
title: "fix(dbt): a partial re-read under new wording no longer replaces a full read on the maps"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: a partial re-read no longer replaces a full read

Closes #2111. The change is dbt-only, adds no columns and changes no served schema.

- **Correctness:**
  - `current_version` now orders by distinct meetings read, then the newest screen. On live data this differs from the old rule only for homelessness p1, p2 and p5, and it keeps their 11,925-meeting readings.
  - Validation is keyed by wording. Both summaries take the wording from `proposition_meeting_reading`, which holds only the current version, so the `rv` subquery gives one row per proposition and cannot fan out the join.
- **Effect on the site:** the publishable counts are identical before and after across all 238 rows. Homelessness p1 officials and p2 public now read not-validated, which is honest because that wording failed (#2089).

- 🔴 None. 🟡 None.
- 🔵 Nits:
  - The meetings count runs over all axes. That is fine, since a screen writes every axis for each meeting it reads.
  - A reworded proposition now needs its re-read to cover at least as many meetings before it shows. That is intended, and the design doc states it.
- Scans (secrets, fabricated data, personal data, destructive changes): none.
- Tests: `dbt build` of the four models, PASS=30; `models.odcs --check` 134 current.

**approve-with-nits**: merge when the required checks are green.
