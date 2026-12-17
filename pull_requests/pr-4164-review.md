---
pr: 4164
branch: feat/1064-claim-review-api
title: "feat(people): admin API to review speaker claims for the moderator screen"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve
---

# PR Review: feat(people): admin API to review speaker claims for the moderator screen

## Summary
Adds the two admin-only routes the agile-navigator moderator screen needs over `speaker_claim`: a queue by status
(oldest first) and approve/reject with `reviewed_at`. Both use `require_admin`, so the `ADMIN_EMAILS` allowlist is
checked at request time. The moderator sees what the person typed, which the review needs, but never their account. The
Corrections page now says how soon an approved change shows, which is true since #4097 serves hide and remove at request
time. Verdict: approve.

## Scope of Change
- Files changed:  5 files changed, 320 insertions(+), 6 deletions(-) (excluding the generated `api.types.ts`, +155 additive)
- Areas touched: api / web_app / web_docs / tests
- Commits: cf48ca15c feat(people): admin API to review speaker claims for the moderator screen
- Range reviewed: `5f8eaed19..cf48ca15c`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge |
| Backend Tests | read before merge |
| API Types | read before merge (types regenerated in the PR) |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- Personal data: the queue returns the person's own typed words to an admin only, which the manual review needs; no
  user id or email is returned, and the log line names only ids, the action and the admin's id (as the existing claim
  route does). Clean.
- Destructive data changes: none; the review only sets `status` and `reviewed_at`.

## Strengths
- The admin gate is the existing `require_admin`, tested both ways (non-admin 403, admin flag without the allowlist 403).
- A test ties the review to serving: an approved hide is what `approved_hide_remove` returns.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The queue has no paging cursor beyond `limit` (max 200). Enough for the pilot's volume.
- Admin-only tables are protected by the API's admin check, not by a database role; a database-level design was offered
  to the owner separately.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1064-…`, `Refs #1064` (one slice of a larger issue) |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Admin pages in agile-navigator | ✅ | API only here; the screen is built there |
| Telemetry and logging | ✅ | spans on both routes; loguru without typed text |
| Docs | ✅ | `people-claim-and-privacy.md` |
| Tests | ✅ | 7 new API tests, Corrections test line |
| Others | n/a | no dbt, packages or scripts change |

## Test Coverage
Run locally: speaker-claim tests (35) passed, `npx vitest run src/pages/Corrections.test.tsx`, `npx tsc --noEmit`, ruff
clean on changed files.

## Verdict
approve. Merge once the four required checks are green.
