---
pr: 3920
branch: feat/3783-phone-table-routes
title: "feat(api): phone number tables and confirm-code routes for text alerts"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve-with-nits
---

# PR Review: feat(api): phone number tables and confirm-code routes for text alerts

## Summary

The second slice of #3783. Migration 122 adds `user_phone` and `text_send`, each with a primary key, a foreign key to `"user"` that cascades on delete, and CHECKs. The ORM models match the migration. Four signed-in, no-store routes let a reader give a US number, get a 6-digit code by text (through `core_lib.sms.send`, which uses the `console` transport by default, so nothing goes out), confirm it, or delete it. Only an HMAC of the code is stored. No number or code is logged, and a test checks that. While reviewing I found that switching numbers skipped the once-a-minute limit, so one account could text many strangers. The second commit fixes it: the minute limit is per account, there is a cap of 5 codes a day, and both are tested. Verdict: approve-with-nits. Nothing here sends an alert yet, and the migration is dev-only until the owner applies it.

## Scope of Change

- Files changed: 15 (about +1,300 / -4, no generated files)
- Areas touched: api, packages (core-lib, hosting), tests, web_docs, Makefile
- Commits: `165565e` feat(api): phone number tables and confirm-code routes for text alerts (#3783); a second commit fixes the per-account limit and adds this review
- Range reviewed: `db0b20b..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing |
| Documentation Build | pending |
| Backend Tests | pending (local run of `tests`, `packages/core-lib/tests` and `packages/hosting` all pass, including the `db` tests on a local throwaway Postgres) |
| API Types | pending (only adds routes; no frontend consumer changed) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Tests use `test-secret`; the HMAC key at runtime is the API's existing `JWT_SECRET_KEY`.
- Fabricated data in a served path: clean. No figures.
- Personal data: the reader's own number is stored. The feature needs it, and the contract on the issue names it. Only the last two digits go back to the client. Logs, spans and `repr` never include the number or the code (`test_no_number_or_code_in_logs`). Account deletion and DELETE remove it (`test_deleting_the_account_deletes_the_number_and_texts`, plus the Postgres test). The tables are runtime-owned: never mirrored to Neon, and `public_reader` can't read them.
- Privacy and data ethics: texting only happens when a signed-in reader asks for a code for a number they typed. It is rate-limited per account (once a minute, 5 a day, to any number), so the route can't be used to text people who didn't ask. Every text says how to stop.
- Destructive or bulky data changes: none. The migration is additive.

## Strengths

- Migration and ORM have matching constraint names, and the migration is tested on Postgres (run twice).
- The code is bound to the reader and the number in the HMAC, and compared in constant time.
- Every route answers `no-store`. `/api/me/phone` is on the never-cache list.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None left. Fixed during review: switching numbers skipped the resend limit (`api/routes/phone.py`, `put_phone`). Before the fix, `sent_at` was read only when the number was unchanged. I checked this by tracing `put_phone`. Fixed and tested by `test_switching_numbers_does_not_skip_the_minute` and `test_at_most_five_codes_a_day_to_any_numbers`.

### 🔵 Nits / suggestions (Minor)

- `api/routes/phone.py`: the 409 for a number held by another account tells the asker that the number is registered. Sign-in plus the rate limits make this hard to abuse at scale. Revisit if abuse shows up.
- The routes use `Depends(...)` defaults (ruff B008), the same as `email_prefs.py`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3783-phone-table-routes`; `Refs #3783` (one slice of a larger issue) |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | Helpers in `core_lib.sms.confirm`; nothing in `scripts/` |
| dbt for transformations | n/a | App runtime tables, not warehouse models |
| Keys | Yes | PK and FK on both tables, CASCADE |
| Docs | Yes | `weekly-email-and-alerts-design.md` "Texts" updated |
| Telemetry and logging | Yes | Spans carry the outcome only; loguru |
| Tests | Yes | 38 route/helper tests and 3 Postgres tests |
| Shared libraries | Yes | core-lib and hosting tests and the root suite run locally |

## Test Coverage

`tests/test_phone_routes_3783.py` covers: number normalising, code hashing, sign-in, no-store, confirm, wrong code, expired code, spent code, the resend limits, 409, a failed send (502) with an immediate retry, delete, the cascade, and no secrets in the logs. `tests/db/test_user_phone_db_3783.py` checks the migration's keys, CHECKs, one text a day and the cascade on Postgres. Not covered yet (later slices): the incoming webhook, the daily job, the Settings UI.

## Verdict

approve-with-nits. Merge when the required checks are green.
