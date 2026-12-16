---
pr: 4073
branch: feat/4059-ask-the-city
title: "feat(short-term-rentals): visitors can ask a city for a number it hasn't published, and send us the reply"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 88e5744ba12f848302c3bf60e8e15c5a3fb6b952
verdict: approve
---

# PR Review: feat(short-term-rentals): visitors can ask a city for a number it hasn't published, and send us the reply

## Summary

Automated review (#648) for PR #4073 on `feat/4059-ask-the-city`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/city_questions.py`
- `api/routes/conversion_events.py`
- `api/routes/short_term_rentals.py`
- `dbt_project/contracts/place_law_area.odcs.yaml`
- `dbt_project/contracts/place_topic_contact.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_place_law_area.yml`
- `dbt_project/models/marts/_schema_place_topic_contact.yml`
- `dbt_project/models/marts/place_law_area.sql`
- `dbt_project/models/marts/place_topic_contact.sql`
- `dbt_project/seeds/_schema_place_law_area_rule.yml`
- `dbt_project/seeds/_schema_topic_office_contact.yml`
- `dbt_project/seeds/place_law_area_rule.csv`
- `dbt_project/seeds/place_license_count.csv`
- `dbt_project/seeds/topic_office_contact.csv`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/scripts/neon/migrations/125_city_questions.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4051-review.md`
- `pull_requests/pr-4073-review.md`
- `tests/test_api_city_questions_4059.py`
- `tests/test_api_rental_rule_areas.py`
- `web_app/src/api/cityQuestions.ts`
- `web_app/src/components/actions/AskCity.test.tsx`
- `web_app/src/components/actions/AskCity.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/components/stance/RulesLayerFrame.tsx`
- `web_app/src/components/stance/rulesLayer.test.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/ruleAreaPopup.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/ask-the-city.md`
- `web_docs/docs/development/codified-law-storage.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `88e5744ba12f`.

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
