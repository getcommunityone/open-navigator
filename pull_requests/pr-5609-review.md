---
pr: 5609
branch: feat/5588-official-links
title: "feat(data): official links for local code, permits, licenses, trash, short-term rentals and property tax (#5588)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: aff00aad3c94c39bcf61c22772b1b82ed7b1baae
verdict: approve
---

# PR Review: feat(data): official links for local code, permits, licenses, trash, short-term rentals and property tax (#5588)

## Summary

Automated review (#648) for PR #5609 on `feat/5588-official-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/public_services.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/public_service_link.odcs.yaml`
- `dbt_project/macros/official_link_rules.sql`
- `dbt_project/models/intermediate/_schema_int_public_service_link__found.yml`
- `dbt_project/models/intermediate/int_public_service_link__found.sql`
- `dbt_project/models/marts/_schema_public_service_link.yml`
- `dbt_project/models/marts/public_service_link.sql`
- `dbt_project/models/staging/_schema_stg_jurisdiction_page_link.yml`
- `dbt_project/models/staging/_sources_website_survey.yml`
- `dbt_project/models/staging/stg_jurisdiction_page_link.sql`
- `dbt_project/seeds/_schema_public_service_link_curated.yml`
- `dbt_project/seeds/public_service_link_curated.csv`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_get_service.py`
- `packages/scrapers/src/scrapers/discovery/meeting_source_fingerprints.py`
- `packages/scrapers/src/scrapers/discovery/page_links.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_service_links_5588.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `tests/db/test_official_links_5588.py`
- `tests/test_api_public_services.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/how-to-actions.md`
- `web_docs/docs/data-sources/public-services.md`
- `web_docs/docs/development/data-center-meeting-sources.md`
- `web_docs/docs/development/help-agent-design.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/integrations/mcp-server.md`

## CI Status

See the PR checks on `aff00aad3c94`.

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
