---
pr: 3517
branch: feat/3514-weekly-edition-pages
title: "feat(editions): /api/editions routes and the This week pages"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: afd2659bdaeb1e2b2469efcd1ad535f2bae8067c
verdict: approve
---

# PR Review: feat(editions): /api/editions routes and the This week pages

## Summary

Automated review (#648) for PR #3517 on `feat/3514-weekly-edition-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/weekly-edition.yml`
- `api/app.py`
- `api/main.py`
- `api/routes/editions.py`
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
- `tests/test_api_editions.py`
- `web_app/src/App.tsx`
- `web_app/src/api/editions.ts`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `afd2659bdaeb`.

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
