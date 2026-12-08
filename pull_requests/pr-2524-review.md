---
pr: 2524
branch: feat/2522-mcp-directions-scripts
title: "feat(mcp): get_directions and standard call/text/email scripts with directions and follow-up links"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 6805ed1c9fe65a935cb5fd5c0b614113e2a92df5
verdict: approve
---

# PR Review: feat(mcp): get_directions and standard call/text/email scripts with directions and follow-up links

## Summary

Automated review (#648) for PR #2524 on `feat/2522-mcp-directions-scripts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/tests/test_actions.py`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/integrations/mcp-server.md`

## CI Status

See the PR checks on `6805ed1c9fe6`.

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
