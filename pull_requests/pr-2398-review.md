---
pr: 2398
branch: feat/2294-get-service-pr
title: "feat(mcp): get_service: official portal, steps and fees for 311 and boat registration"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 3562f622253a2485a8e0854ac5d77a3700b28a3a
verdict: approve
---

# PR Review: feat(mcp): get_service: official portal, steps and fees for 311 and boat registration

## Summary

Automated review (#648) for PR #2398 on `feat/2294-get-service-pr`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_get_service.py`
- `web_docs/docs/development/help-agent-design.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/integrations/mcp-server.md`

## CI Status

See the PR checks on `3562f622253a`.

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
