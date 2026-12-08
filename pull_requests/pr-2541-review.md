---
pr: 2541
branch: feat/2540-script-roles-resources
title: "feat(mcp): script roles for homelessness, a loved one in prison, and talking politics with family"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 5dc4e3941af827971698dc58398a20c7091dcb75
verdict: approve
---

# PR Review: feat(mcp): script roles for homelessness, a loved one in prison, and talking politics with family

## Summary

Automated review (#648) for PR #2541 on `feat/2540-script-roles-resources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_scripts.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`

## CI Status

See the PR checks on `5dc4e3941af8`.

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
