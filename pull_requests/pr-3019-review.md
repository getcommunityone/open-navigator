---
pr: 3019
issue: 2883
branch: fix/2883-response-cache-test-404
title: "fix(api): keep the response cache probe ahead of the SPA catch-all"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (nightly self-patch)
verdict: approve
---

# PR Review: fix(api): keep the response cache probe ahead of the SPA catch-all

## Summary
The #2383 cache test appended a probe route to the live app. With a built frontend present (`api/static/index.html`),
`api/main.py` registers the `/{full_path:path}` SPA catch-all last, and it answers unmatched `/api/*` paths with 404,
so the probe was shadowed. The test now moves the probe to the front of the route list. Every assertion is kept; the
cache itself was not broken and `api/main.py` is unchanged. Approve.

## Scope of Change
- Files changed: 2 (excluding this review): the test and `web_docs/docs/development/rate-limits.md`
- Commits: `60d06a62` fix(api): keep the response cache probe ahead of the SPA catch-all

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Read on the commit that carries this file before merging. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All four clean. Test-only change plus one doc paragraph.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- CI has no built SPA, so CI alone never showed the 404; the reproduction relied on a placeholder `api/static/index.html`.
  A test that runs with a placeholder build would keep this from regressing silently.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2883; branch `fix/2883-response-cache-test-404`; `Closes #2883` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | nothing in `scripts/` |
| Docs | Yes | `web_docs/docs/development/rate-limits.md` |
| Tests | Yes | Old test fails `404 == 200` with a placeholder build; passes after, with and without it |

## Test Coverage
`pytest tests/test_api_response_cache_2383.py`: 2 passed (with and without a placeholder build). `pytest tests`: 2355
passed, 92 skipped. `ruff check` clean.

## Verdict
approve.
