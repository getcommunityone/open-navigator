---
pr: 4061
branch: feat/1064-is-this-you
title: "feat(people): \"Is this you?\" on quoted comments opens the claim request"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator (cloud worker 2)
verdict: approve-with-nits
---

# PR Review: feat(people): "Is this you?" on quoted comments opens the claim request

## Summary
Adds an **Is this you?** button to quote cards that carry a served comment id (today the data center "Who spoke up"
quotes). A reader who isn't signed in sees a short note and the sign-in choices. A signed-in reader picks claim,
correct, hide, remove or feedback, and the form posts to the existing `POST /api/people/comments/{id}/claim` (#3934).
It also fixes a real gap: `/people/comments` was missing from `AUTH_PATH_PREFIXES`, so the token was never sent to
those routes. The client's rules match `SpeakerClaimIn` exactly. Approve with nits.

## Scope of Change
- Files changed: 11 (web_app components, lib, auth context, tests; one docs page; this review)
- Areas touched: web_app / web_docs / pull_requests
- Commits: ad2e04c0b feat(people): "Is this you?" on quoted comments opens the claim request; plus the review-fix commit
- Range reviewed: `a598a8200..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the PR before merge |
| PR conventions | read on the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no figures; test wording is test-only).
- Personal data: clean. Nothing is looked up or enriched; only what the person types is sent, to a route that stores it
  pending and lets them delete it. The component logs nothing.
- Destructive data changes: none.

## Strengths
- Validation mirrors the API rule for rule (claim/correct need the meeting and the gist; hide/remove never send a name).
- `useOptionalAuth` keeps `SideColumn` and `PositionsBlock` rendering without an `AuthProvider`.
- The missing auth prefix is fixed, with a test.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/IsThisYou.tsx`: `login()` only honours a `returnTo` on this site's origin
  (`AuthContext.tsx` login), and the first version passed a bare path, so sign-in landed on the home page. **Fixed in
  this PR** (origin + path + search).
- `web_app/src/lib/api.ts` catch block logs `console.error('[FETCH] Error:', url, error)`; a FastAPI 422 echoes the
  submitted input, so typed text could reach the reader's own browser console. Local only and unlikely (the client
  checks first); left as is.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1064-...`, `Refs #1064`, issue has the four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Docs | ✅ | `people-claim-and-privacy.md` updated |
| Telemetry and logging | ✅ | API client spans unchanged |
| Tests | ✅ | `IsThisYou.test.tsx`, `speakerClaim.test.ts`, `needsAuth.test.ts` |
| Privacy (AGENTS.md) | ✅ | no lookup, no contact, manual review |

## Test Coverage
Run locally: `npx vitest run src/components/stance src/lib` (all passed), `npx tsc --noEmit` clean. Not covered:
the click-through (the repo has no DOM test library); the states are tested by static render.

## Verdict
approve-with-nits: nothing blocks; the one functional nit is fixed here.
