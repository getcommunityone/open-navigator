---
pr: 4327
branch: feat/4319-places-of-worship
title: "feat(web_app): a Places of worship section shows the help they give, with no giving"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: af4249cd55d6d955bcb79ccc3917832325ba0b85
verdict: approve
---

# PR Review: feat(web_app): a Places of worship section shows the help they give, with no giving

## Summary

Automated review (#648) for PR #4327 on `feat/4319-places-of-worship`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/homeless_resources.py`
- `api/routes/organizations.py`
- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/macros/place_of_worship_flag.sql`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/seeds/_schema_place_of_worship_rule.yml`
- `dbt_project/seeds/place_of_worship_rule.csv`
- `dbt_project/tests/assert_place_of_worship_rule_cases.sql`
- `pull_requests/pr-4327-review.md`
- `tests/test_api_organization_can_give.py`
- `web_app/src/api/homelessResources.ts`
- `web_app/src/components/actions/RecordActions.test.tsx`
- `web_app/src/components/actions/recordActionPlan.ts`
- `web_app/src/components/place/PlacesOfWorship.test.tsx`
- `web_app/src/components/place/PlacesOfWorship.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/OrganizationPage.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/utils/neutralLine.ts`
- `web_docs/docs/data-sources/homeless-resources.md`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `af4249cd55d6`.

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
