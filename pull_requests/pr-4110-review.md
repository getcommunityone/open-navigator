---
pr: 4110
branch: feat/4086-offered-sign-in
title: "feat(auth): sign-in screens offer only the providers set up on the site"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (general-purpose, read-only) and coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: feat(auth): sign-in screens offer only the providers set up on the site

## Summary
Adds `GET /api/auth/providers` (the providers whose client id and secret are both set, names only), a shared hook that
narrows the six sign-in screens to those providers, a test that `dev_site.py` and `dev_site.tf` name the same
secrets, and each provider's return address in `azure-services.md`. The reviewer confirmed the hook is called before
every early return, the route can't collide with `/login/{provider}` or `/callback/{provider}`, `/api/auth` isn't
cached, no setting's value leaves the server, and the docs match the code. No Azure or Key Vault change is made.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 13 (+ this review); areas: api, web_app, packages (hosting tests), web_docs
- Commits: the feat commit; the bot's auto-review (replaced by this file); this review
- Range reviewed: `2e033cffa..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; local pytest (auth, oauth, dev site) 52 passed, vitest hook test passed, `tsc --noEmit` clean, API types regenerated |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The route returns provider names only; a test checks no value appears. The docs name secrets, never values.
- Fabricated data: none.
- Personal data: none.
- Destructive data or infrastructure changes: none. No Terraform resource changes; the tf file is only read by a test.

## Strengths
- One request per page, shared by every screen; a failed or slow answer keeps today's behaviour.
- The secrets-consistency test turns an easy-to-miss mismatch (script writes a secret the app never reads) into a CI failure.

## Findings
### 🔴 Blocking (Critical)
- Fixed here: the Frontend Build failed because `FollowTargetButton.test.tsx` calls `SignInToFollow` as a plain function, which can't call a hook. `SignInToFollow` now takes `providers` as a prop, and its callers (`FollowTargetButton`, `SaveFavoritePlaceButton`) call `useOfferedProviders`. Full `npx vitest run`: 403 files, 3233 passed.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/hosting/tests/test_dev_site_3843.py`: the block ends at the first `}`, so an interpolation in the secrets map would cut it short. It is five plain pairs today.
- `api/routes/auth.py`: `configured_providers` treats a whitespace-only setting as unset; `oauth_login` only checks empty. Harmless (it only hides more).
- IsThisYou and AdminLayout fetch the list even when no sign-in buttons show; it is one shared request.
- Buttons the site can't start disappear once the answer arrives (a small layout shift), by design.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/4086-...`, `Refs #4086` (owner steps remain) |
| Conventional Commits | Pass | co-author trailer present |
| Cloud infrastructure: only the owner changes it | Pass | nothing applied or changed; secrets wiring left to the owner with the apps |
| Privacy | Pass | no setting values or user data served or logged |
| Telemetry | Pass | the route is traced by the FastAPI instrumentation; it does no I/O |
| Docs | Pass | `azure-services.md`, "Sign-in methods (#4086)" |
| Tests | Pass | pytest for the route and the secrets match; vitest for the hook |
| dbt, Naming, Keys, Calendar years, Scope label, Match evidence | n/a | not touched |

## Test Coverage
Route: order, missing id or secret, names-only response, every listed provider has a login config. Hook: order kept,
unknown shows all, one shared request, failed or odd answer shows all. Not covered: a component-level render with the
answer applied (no DOM in vitest; the hook's pure filter is tested).

## Verdict
approve-with-nits
