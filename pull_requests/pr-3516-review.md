---
pr: 3516
branch: feat/3511-weekly-edition-data
title: "feat(editions): weekly_edition and weekly_edition_item models, place_county link and a dry-run workflow"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: f80f31a6eda2cff2a9b08979c7c806adf0f65786
verdict: approve
---

# PR Review: feat(editions): weekly_edition and weekly_edition_item models, place_county link and a dry-run workflow

## Summary

Automated review (#648) for PR #3516 on `feat/3511-weekly-edition-data`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/weekly-edition.yml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/weekly_edition.odcs.yaml`
- `dbt_project/contracts/weekly_edition_item.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/weekly_edition_week.sql`
- `dbt_project/models/intermediate/_schema_int_weekly_edition.yml`
- `dbt_project/models/intermediate/int_weekly_edition__meeting.sql`
- `dbt_project/models/intermediate/int_weekly_edition__meeting_copy.sql`
- `dbt_project/models/intermediate/int_weekly_edition__member.sql`
- `dbt_project/models/intermediate/int_weekly_edition__source.sql`
- `dbt_project/models/intermediate/int_weekly_edition__spine.sql`
- `dbt_project/models/marts/_schema_weekly_edition.yml`
- `dbt_project/models/marts/place_county.sql`
- `dbt_project/models/marts/weekly_edition.sql`
- `dbt_project/models/marts/weekly_edition_item.sql`
- `dbt_project/tests/assert_weekly_edition_item_has_edition.sql`
- `dbt_project/tests/assert_weekly_edition_quiet_week.sql`
- `dbt_project/tests/assert_weekly_edition_rollup_contains_place_lines.sql`
- `dbt_project/tests/assert_weekly_edition_weeks_continue.sql`
- `tests/db/test_weekly_edition_3511.py`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `f80f31a6eda2`.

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
