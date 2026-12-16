---
pr: 3844
issue: 2345
verdict: approve
---

# PR #3844 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `docs/2345-locks-section`, `Refs #2345` (one Done-when item of a larger issue); the issue has all four parts.
- **Scans:** docs only; no secrets, no figures beyond the counted 30 modules (from `grep -ril "add column if not exists" packages/*/src`), no personal data.
- **Correctness:** the lock modes match the PostgreSQL "Explicit Locking" table: ACCESS SHARE for reads, ROW EXCLUSIVE for row writes, SHARE UPDATE EXCLUSIVE for vacuum/analyze/concurrent index builds, SHARE for a plain index build, SHARE ROW EXCLUSIVE on the referenced table for a foreign key, EXCLUSIVE for a concurrent materialized-view refresh, ACCESS EXCLUSIVE for rename/add column/drop/truncate/plain refresh/replacing a view. The swap-retry text matches `postgres__rename_relation` (10 s per attempt, 120 attempts by default). The incident example matches the 7 December comment on #2345.
- **Docs placement:** an existing governed page under `web_docs/docs/development/`; the relative link resolves.

No blocking findings.
