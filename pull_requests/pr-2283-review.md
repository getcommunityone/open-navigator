---
pr: 2283
branch: feat/mcp-server-openpublica-compatible
title: "feat(mcp): Open Publica-compatible MCP server over the public API"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 5f376edb14320080f2f9566b0b133a8075a95473
verdict: approve
---

# PR Review: feat(mcp): Open Publica-compatible MCP server over the public API

## Summary

Automated review (#648) for PR #2283 on `feat/mcp-server-openpublica-compatible`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/mcp-server/pyproject.toml`
- `packages/mcp-server/server.json`
- `packages/mcp-server/src/navigator_mcp/__init__.py`
- `packages/mcp-server/src/navigator_mcp/api.py`
- `packages/mcp-server/src/navigator_mcp/documents.py`
- `packages/mcp-server/src/navigator_mcp/http_app.py`
- `packages/mcp-server/src/navigator_mcp/places.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/src/navigator_mcp/tools.py`
- `packages/mcp-server/tests/fixtures/openpublica_tools_contract.json`
- `packages/mcp-server/tests/test_http_app.py`
- `packages/mcp-server/tests/test_tools.py`
- `uv.lock`
- `web_docs/docs/development/mcp-server.md`

## CI Status

See the PR checks on `5f376edb1432`.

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
