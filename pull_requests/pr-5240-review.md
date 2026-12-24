---
pr: 5240
branch: feat/5239-shelter-local-contact
title: "feat(help): give the local homelessness contact when someone asks for shelter (#5239)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 1edcc7e1855d6fd912f00f47a25fc25b4f063365
verdict: approve
---

# PR Review: feat(help): give the local homelessness contact when someone asks for shelter (#5239)

## Summary

Automated review (#648) for PR #5240 on `feat/5239-shelter-local-contact`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/homeless_resources.py`
- `dbt_project/contracts/continuum_of_care.odcs.yaml`
- `dbt_project/contracts/continuum_of_care_jurisdiction.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/tests/test_help.py`
- `tests/test_api_homeless_resources.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/continuums-of-care.md`
- `web_docs/docs/development/help-agent-design.md`

## CI Status

See the PR checks on `1edcc7e1855d`.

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
