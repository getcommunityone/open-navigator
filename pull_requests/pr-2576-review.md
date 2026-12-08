---
pr: 2576
branch: feat/2573-guidance-panel
title: "feat(mcp): keep guidance out of forwardable scripts; separate, toggleable guidance block"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 207194fa987fb017aca71dda856bc39aee4d69be
verdict: approve
---

# PR Review: feat(mcp): keep guidance out of forwardable scripts; separate, toggleable guidance block

## Summary

Automated review (#648) for PR #2576 on `feat/2573-guidance-panel`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_help.py`
- `packages/mcp-server/tests/test_local_issue.py`
- `packages/mcp-server/tests/test_scripts.py`
- `pull_requests/pr-2576-review.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`

## CI Status

See the PR checks on `207194fa987f`.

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
