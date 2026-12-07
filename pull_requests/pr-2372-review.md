---
pr: 2372
branch: feat/2294-find-help
title: "feat(mcp): find_help: real help near a person for one need, with 211/988"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(mcp): find_help: real help near a person for one need, with 211/988

## Summary
Adds step 1 of the owner-approved help agent design (#2294): an MCP tool `find_help(place, need, latitude, longitude, limit)`
that reads `GET /api/homeless-resources` and returns real listings with their source, link and date, or `available: false`
with 211 (and 988 for crisis needs). Needs whose source isn't loaded yet (mental health, addiction, dental, jobs) say which
follow-up issue covers them and never return invented rows. Domestic violence shelters come back without address or
distance. Tested with 10 known-answer tests and live against a local API (Tuscaloosa shelters 2, food near a point 75,
health care 3, women/pets 0 → 211). Approve.

## Scope of Change
- Files changed: 6 (+347 / -1)
- Areas touched: packages (mcp-server), web_docs, pull_requests
- Commits: b39b8b66 feat(mcp): find_help: real help near a person for one need, with 211/988 (#2294)
- Range reviewed: `origin/main..feat/2294-find-help`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass |
| Documentation Build | pass |
| Backend Tests, Frontend Build, API Types | pending at review time; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Test fixtures stay in `tests/`; the served path returns only API rows or an empty/unavailable state. 211/988 are real public lines.
- Personal data: clean. The person's coordinates go to the API for one call and are not logged, traced or echoed (test asserts the point is not in the output). No logging or spans added in `help.py`.
- Destructive data changes: none.

## Strengths
- Honest empty states point to 211 instead of filling gaps.
- DV location withholding enforced again at the tool layer, not only in the mart.
- Versioned output (`FIND_HELP_VERSION`) per AGENTS.md "Context for models and agents".

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The design lists HUD CoC contacts on `shelter` answers; that waits on #2355, as the design says.
