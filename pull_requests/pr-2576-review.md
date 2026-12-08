---
pr: 2576
branch: feat/2573-guidance-panel
title: "feat(mcp): keep guidance out of forwardable scripts; separate, toggleable guidance block"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: c376eecddc34dbc973d3177bd785e8bc2ee74854
verdict: approve
---

# PR Review: feat(mcp): keep guidance out of forwardable scripts; separate, toggleable guidance block

## Summary

Automated review (#648) for PR #2576 on `feat/2573-guidance-panel`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_scripts.py`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`

## CI Status

See the PR checks on `c376eecddc34`.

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
