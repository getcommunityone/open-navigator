---
pr: 3983
branch: feat/2897-mcp-care-links
title: "feat(mcp): get_service returns care links and the 911 notice for ER, urgent care and doctor"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve
---

# PR Review: feat(mcp): get_service returns care links and the 911 notice for ER, urgent care and doctor

## Summary

The help agent's `get_service` now answers `emergency_room`, `urgent_care` and `doctor` from `GET /api/help/care-links`,
with the 911 notice first, as #2897 asks. Links only; nothing about the person is sent or kept. Refs #2897 (the seed
and the place page remain).

## Scope of Change

- Files changed: 5, plus this review
- Areas touched: packages (mcp-server), web_docs
- Range reviewed: `origin/main..feat/2897-mcp-care-links`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. The tool passes through what the API serves; with no rows it says no links are loaded.
  Test fixtures use `example.org` and 555 numbers and stay in tests.
- **Personal data:** clean. Only the place and kind go to the API; nothing is stored or logged.
- **Destructive changes:** none.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `EMERGENCY_NOTICE` is written in both `api/routes/care_links.py` and `navigator_mcp/help.py` (the MCP package can't
  import `api`). A test in each pins the wording; if it changes, change both.
- `ruff check` reports an import-order finding in `tests/test_get_service.py` that predates this change.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `feat/2897-…`, `Refs #2897`; the issue has the four parts |
| Conventional Commits | yes, with co-author trailer |
| New Python in `packages/` | yes |
| Docs | `mcp-server.md`, `help-agent-design.md` updated |
| Tests | 5 new tests; each fails without the change |
| Shared libraries | `packages/mcp-server` tests: 120 passed, 1 skipped; no other package imports it |

## Verdict

approve. Merge once the required checks are green.
