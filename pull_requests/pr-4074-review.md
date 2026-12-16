---
pr: 4074
branch: feat/4060-city-reply-queue
title: "feat(mcp): review queue for the replies cities send readers, and publish confirmed counts"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 41661d4d82c0c1e2cb25889fb9010a0ab00dfdbe
verdict: approve-with-nits
---

# PR Review: feat(mcp): review queue for the replies cities send readers, and publish confirmed counts

## Summary

Automated review (#648) for PR #4074 on `feat/4060-city-reply-queue`. Heuristic rubric scans ran on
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
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/law/_schema_stg_law.yml`
- `dbt_project/models/staging/law/stg_place_license_count.sql`
- `dbt_project/seeds/_schema_place_law_area_rule.yml`
- `dbt_project/seeds/_schema_topic_office_contact.yml`
- `dbt_project/seeds/place_law_area_rule.csv`
- `dbt_project/seeds/place_license_count.csv`
- `dbt_project/seeds/topic_office_contact.csv`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/city_questions/__init__.py`
- `packages/ingestion/src/ingestion/city_questions/review.py`
- `packages/ingestion/tests/test_city_questions_review_4060.py`
- `packages/mcp-server/src/navigator_mcp/city_reply_admin.py`
- `packages/mcp-server/tests/test_city_reply_admin.py`
- `pull_requests/pr-4051-review.md`
- `tests/test_api_city_questions_4059.py`
- `tests/test_api_rental_rule_areas.py`
- `web_app/src/api/cityQuestions.ts`
- `web_app/src/components/actions/AskCity.test.tsx`
- `web_app/src/components/actions/AskCity.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/components/stance/RulesLayerFrame.tsx`
- `web_app/src/components/stance/rulesLayer.test.tsx`
- `web_app/src/lib/analytics.ts`
- …and 6 more

## CI Status

See the PR checks on `41661d4d82c0`.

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

**approve-with-nits**
