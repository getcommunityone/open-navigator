---
pr: 4723
branch: fix/2982-unit-test-array-cast
title: "fix(dbt): use format: sql for integer[] fixtures in #2982 unit tests"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: fix(dbt): use format: sql for integer[] fixtures in #2982 unit tests

## Summary
Switches the `meeting_comment` unit-test fixture rows in `dbt_project/models/marts/_schema_topic_openpublica_comment.yml` (+3/-2) and `dbt_project/models/marts/_schema_topic_place_comment.yml` (+3/-2) to `format: sql` with `array[100001]::integer[]` to fix dbt-postgres's `syntax error at or near "ARRAY"` on dict-row array literals (`Refs #2982`).

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Test-fixture YAML only.
- **Conventions & sync:** Clean. Exact column names preserved with explicit `::text` / `::integer[]` casts, matching repo `format: sql` convention. Branch `fix/2982-unit-test-array-cast` (slug 20 chars), `Refs #2982`, Jira Attributes table (`READ` / `READ-3.1 (SCRUM-1582)` / `SCRUM-1769`), `jcbowyer`, no overlap with open PR #4722.

## Verification
- Full diff, `format: sql` repo convention, and open PR list inspected directly.
- Wait for CI checks to pass green before merging; live `dbt build --select topic_openpublica_comment topic_place_comment` is queued behind `hosting.dbt_guard`.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Confirm both unit tests pass in the queued `dev` `dbt build` before closing `#2982`.
