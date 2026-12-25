---
pr: 5307
issue: 5255
branch: test/5255-distinct-free-ports
title: "test(start-all): give the three sandbox services three different ports"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: give the three sandbox services three different ports

## Summary
Closes #5255. Test-only change: `_free_ports(n)` keeps every socket open until all n are bound, so the API, web and docs fake servers never share a port. A new test uses a socket stand-in that reuses closed ports, as the OS can. Under it the old helper returns the same port three times, and the new one returns three different ports.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- A port can still be taken by another process between the close and the fake server's bind. That race is far rarer than one port being handed out twice, and is the usual trade-off for tests that start servers.
- The 2 `PLW1510` ruff warnings in the file are already on main.

## Tests
`pytest tests/test_start_all_787.py`: 11 passed.

## Verdict
approve-with-nits
