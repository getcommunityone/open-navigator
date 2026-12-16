---
pr: 4051
branch: feat/4050-str-license-caps
title: "feat(short-term-rentals): show license caps and the current rental count on the rules map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 4067229aa1425415b6f495ddc6f1ed370362e7b5
verdict: approve
---

# PR Review: feat(short-term-rentals): show license caps and the current rental count on the rules map

## Summary

Automated review (#648) for PR #4051 on `feat/4050-str-license-caps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/short_term_rentals.py`
- `dbt_project/contracts/place_law_area.odcs.yaml`
- `dbt_project/models/marts/_schema_place_law_area.yml`
- `dbt_project/models/marts/place_law_area.sql`
- `dbt_project/seeds/_schema_place_law_area_rule.yml`
- `dbt_project/seeds/place_law_area_rule.csv`
- `dbt_project/seeds/place_license_count.csv`
- `tests/test_api_rental_rule_areas.py`
- `web_app/src/components/stance/RulesLayerFrame.tsx`
- `web_app/src/components/stance/rulesLayer.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/ruleAreaPopup.ts`
- `web_docs/docs/development/codified-law-storage.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `4067229aa142`.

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
