---
pr: 2583
branch: feat/2582-do-avoid
title: "feat(mcp): do and avoid lists with specific instructions in every script's guidance"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 6c0b9872297621710835f358b122565656a051c3
verdict: approve
---

# PR Review: feat(mcp): do and avoid lists with specific instructions in every script's guidance

## Summary

Automated review (#648) for PR #2583 on `feat/2582-do-avoid`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/tests/test_scripts.py`
- `web_docs/docs/development/mcp-server.md`
- `web_docs/docs/development/script-templates.md`

## CI Status

See the PR checks on `6c0b98722976`.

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
