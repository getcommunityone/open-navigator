---
pr: 4112
branch: feat/3912-government-claim
title: "feat(api): a government claims its hosted community page through an official's address"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (api-specialist, read-only) and coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: feat(api): a government claims its hosted community page through an official's address

## Summary
Adds `POST|GET /api/community-sites/{jurisdiction_id}/claim`: a signed-in user claims a government's hosted page, and
the claim is verified when the user's sign-in email hashes to a current official's `email_sha256` in
`person_government` (the person-claim check); otherwise it waits for review by hand. A community page answers 409 and a
taken-down page 410. The app-owned `community_site_claim` table is registered as a runtime table everywhere the others
are. The reviewer found no route conflict, correct SQL against the `person_government` schema, no email or hash in any
response or log, and an appropriate, idempotent migration-119 list edit. Two should-fix items are fixed here.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 10 (+ this review); areas: api, packages (hosting), Makefile, web_app (generated types), web_docs
- Commits: 3ddf46d3b feat(api): …; a6cb51478 docs(pr-4112): auto-write rubric review (replaced by this file); this commit (review fixes, review file)
- Range reviewed: `a72072259..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; local related suites 362 passed, API types regenerated |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: none.
- Personal data: the table holds a `user_id` and the matched official's `person_id`, never an email or hash. It is excluded from the read-only role (migration 119), the Neon sync (`RUNTIME_OWNED`) and the shareable dumps (`PII_EXCLUDE_TABLES`). Logs carry the claim id, place and user id only.
- Destructive data changes: none. Migration 119 gains one name in an idempotent REVOKE list (owner-applied).

## Strengths
- Reuses the person-claim hash and constant-time comparison; a rejected claim can't be re-verified by retrying.
- Takes the eligibility rule into account: hosted pages are for governments with no website, so a domain check couldn't work.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed here: `api/models.py` names the `user_id` FK (`fk_community_site_claim_user`), as `user_email_pref` does.
- Fixed here: `api/routes/community_site_claims.py` re-applies the check after losing an insert race, so a concurrent verifying request is not dropped.
- Open (nit-level): the POST has no rate limit; it is sign-in gated and idempotent per user and place. A per-user limit can come with the "From [government]" slice if abuse shows.
### 🔵 Nits / suggestions (Minor)
- Verified-email question: there is no password sign-up (`hashed_password` is never set in `api/`), so every account email comes from an OAuth provider, as for person claims.
- `person_id` now has a comment saying why it has no FK.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/3912-...`, `Refs #3912`; contract posted on the issue as a dated comment |
| Conventional Commits | Pass | co-author trailer present |
| Keys | Pass | PK and `user_id` FK; `jurisdiction_id` has no DB FK (a view), documented as for the takedown table |
| Privacy | Pass | see scans |
| Admin pages live in agile-navigator | Pass | no admin screen added; review of pending claims is listed as agile-navigator work |
| Telemetry and logging | Pass | OTel span `community_site_claim`; loguru without personal data |
| Docs | Pass | `hosted-community-websites-design.md`, "Built: a government claims its page" |
| Tests | Pass | `tests/test_api_community_site_claim_3912.py` |
| dbt, Naming, Calendar years | n/a | not touched |

## Test Coverage
Sign-in required; verification by an official's address without leaks; pending otherwise; one row per user and place;
rejected stays rejected; 409, 404, 410; GET returns only the caller's claim; hash matching; route registered and table
runtime-owned. Not covered: the race path (needs two concurrent sessions).

## Verdict
approve-with-nits
