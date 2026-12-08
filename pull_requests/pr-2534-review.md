---
pr: 2534
branch: feat/2530-crisis-text-line-templates
title: "feat(mcp): Crisis Text Line in scripts, a self-support role, and script templates in the docs"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: b597e1dd97bf7e4dc7f51207456549bb6e2e7bc6
verdict: approve
---

# PR Review: feat(mcp): Crisis Text Line in scripts, a self-support role, and script templates in the docs

## Summary

Automated review (#648) for PR #2534 on `feat/2530-crisis-text-line-templates`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/tests/test_actions.py`
- `packages/mcp-server/tests/test_get_service.py`
- `packages/mcp-server/tests/test_help.py`
- `packages/mcp-server/tests/test_http_app.py`
- `packages/mcp-server/tests/test_local_issue.py`
- `packages/mcp-server/tests/test_scripts.py`
- `packages/mcp-server/tests/test_tools.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`
- `web_docs/docs/integrations/mcp-server.md`

## CI Status

See the PR checks on `b597e1dd97bf`.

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
