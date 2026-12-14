---
pr: 3543
branch: fix/3518-quiet-editions
title: "fix(editions): build quiet editions only from launch week and cap topic lines"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 235da0dcfa29215a5ac64e1aae4984f0ce70a7d1
verdict: approve
---

# PR Review: fix(editions): build quiet editions only from launch week and cap topic lines

## Summary

Automated review (#648) for PR #3543 on `fix/3518-quiet-editions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/weekly_edition.odcs.yaml`
- `dbt_project/contracts/weekly_edition_item.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_weekly_edition.yml`
- `dbt_project/models/intermediate/int_weekly_edition__spine.sql`
- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `dbt_project/models/marts/weekly_edition.sql`
- `dbt_project/models/marts/weekly_edition_item.sql`
- `dbt_project/tests/assert_weekly_edition_rollup_contains_place_lines.sql`
- `dbt_project/tests/assert_weekly_edition_topic_cap.sql`
- `dbt_project/tests/assert_weekly_edition_weeks_continue.sql`
- `pull_requests/pr-3543-review.md`
- `tests/db/test_editions_api_gaps_3518.py`
- `tests/db/test_weekly_edition_3511.py`
- `tests/test_api_editions.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `235da0dcfa29`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
