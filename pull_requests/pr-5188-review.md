---
pr: 5188
branch: fix/5183-mcp-participation-get
title: "fix(mcp): get_meeting_participation calls the client method that exists"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 1934498ea829a10b981178b0f2d4adb8e4d2c8e8
verdict: approve
---

# PR Review: get_meeting_participation calls the client method that exists

## Summary

Closes #5183. One call in the MCP server changes from a method that doesn't exist to `get_json`, with a 404 handled. This
review was written by the session that wrote the change.

## Evidence

- `packages/mcp-server/tests`: 134 passed. The three participation tests fail on the old code with `AttributeError`.
- Run against the local API, the tool returns Tuscaloosa's checked instructions.

## Checks

- **Contract:** same tool name and output keys. A 404 gives `available: false` and a note.
- **Tests:** the real `NavigatorAPI` over a stubbed network replaces the fake that hid the bug.
- **Fabricated data, privacy, neutrality:** no text or data changes; the address served is the city clerk's official one.
- **Docs:** none needed; the documented behaviour is what now works.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

None.

## Verdict

**approve**
