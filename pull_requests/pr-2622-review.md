---
pr: 2622
branch: feat/2581-where-inside
title: "feat(help): show where inside the building (suite, floor) for help listings"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: b75304f75ed9e7e5ce6fe0690b32422a1d4f842e
verdict: approve
---

# PR Review: feat(help): show where inside the building (suite, floor) for help listings

## Summary

Automated review (#648) for PR #2622 on `feat/2581-where-inside`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/homeless_resources.py`
- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/macros/address_where_inside.sql`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/tests/test_help.py`
- `tests/test_api_homeless_resources.py`
- `web_app/src/api/homelessResources.ts`
- `web_app/src/components/place/GetHelpHere.test.tsx`
- `web_app/src/components/place/GetHelpHere.tsx`
- `web_docs/docs/data-sources/homeless-resources.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`

## CI Status

See the PR checks on `b75304f75ed9`.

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
