---
pr: 3964
branch: feat/245-governing-body-officials
title: "feat(api): officials and contact routes of the body that governs an address"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve
---

# PR Review: feat(api): officials and contact routes of the body that governs an address

## Summary

Adds `GET /api/governing-body/officials?address=`. It resolves the governing body with #244's rule and lists that body's current officials and their official contacts. It uses the same SQL as the existing `/api/officials/contacts` and `/county-contacts` routes. The empty and unpublished states are explicit and nothing is filled in, the address is never stored or logged, and both address routes are now on the response cache's never list. Verdict: approve. A small read-only route over a published table, with tests for every branch.

## Scope of Change

- Files changed: 5 (+~300 / -0)
- Areas touched: api, packages (core-lib), tests, web_docs
- Commits: feat(api): officials and contact routes of the body that governs an address (#245)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing |
| Documentation Build | pending |
| Backend Tests | pending (local: new tests, #244 tests and the cache allowlist test pass) |
| API Types | pending (adds one schema route; no TS consumer) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Officials come only from `contact_official`, and an empty answer stays empty with a note. The test names and contacts are synthetic and stay in the test.
- Personal data: the visitor's address is passed to #244's Census lookup only. It is never stored or logged, and the route is on the never-cache list. Officials' official contacts are public in their role (#2363).
- Privacy and data ethics: clean. No contacting.
- Destructive or bulky data changes: none.

## Strengths

- Reuses the existing officials SQL by import (aliased so it doesn't clash with `governing_body._SQL`; a test would have caught that clash).
- `state_code_for_geoid` handles a body we don't hold without guessing a jurisdiction id.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `place_key` drops trailing kind words ("city", "town"…), so a place really named "… Township" in a town state matches its government by its base name. That mirrors how `contact_official` names governments today.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/245-...`, `Refs #245`; contract posted on the issue before the commit |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `core_lib.jurisdictions.state_fips` |
| Docs | Yes | `governing-bodies.md` section |
| Telemetry and logging | Yes | span with basis/state/count only |
| Tests | Yes | 8 |

## Test Coverage

Every branch of the new route is covered. Live Census and warehouse data are not, by design (fakes only).

## Verdict

approve. Merge when the required checks are green.
