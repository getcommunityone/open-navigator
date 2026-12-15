---
pr: 3629
branch: feat/3576-email-delivery
title: "feat(email): email delivery with one-click unsubscribe and CAN-SPAM footer"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: read-only general-purpose subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(email): email delivery with one-click unsubscribe and CAN-SPAM footer

## Summary
This PR builds row 1 of the Weekly email and alerts design (#3618) for #3576:

- `core_lib.email`: message model, `send`, and smtp/console/fake transports, with a builder that refuses a message missing a CAN-SPAM or RFC 8058 part.
- HMAC unsubscribe tokens.
- Public `GET`/`POST /api/unsubscribe`.
- Migration 119 and its ORM models.
- The `/unsubscribe` page.
- Docs.

The read-only review found one Critical bug: `List-Unsubscribe` went out RFC 2047-encoded because the header is longer than 78 characters, so mail apps would never show one-click unsubscribe. It also found one Important issue: on a database error, logs and spans held the user id and target. Both are fixed in the follow-up commit, each with a regression test that fails without the fix. Three Minor items were also handled. The verdict is approve-with-nits. The nits are below, and required CI had not started on the PR when this was written.

## Scope of Change
- Files changed: 34 (about +2,860 / -20; no generated files)
- Areas touched: api / web_app / web_docs / packages (core-lib, hosting) / tests / Makefile
- Commits:
  - `94af1b494` feat(email): email delivery with one-click unsubscribe and CAN-SPAM footer
  - (follow-up) fix(email): plain List-Unsubscribe on the wire, 503 without ids on database errors, review fixes
- Range reviewed: `cd983411b..HEAD`

## CI Status
| Check | Status |
|---|---|
| CodeQL (actions, javascript-typescript, python) | pass |
| Frontend Build / Documentation Build / Backend Tests / API Types | not started on the PR when reviewed (Actions was busy with `main` pushes); re-check before merge |
| PR conventions | not started when reviewed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. gitleaks passed. `.env.example` holds names and empty values only. Test secrets are obvious synthetic strings.
- **Fabricated data in a served path:** clean. The page shows only what the API returns. A missing place or topic name falls back to "this place" / "this topic", never an invented name.
- **Personal data:**
  - Clean after the fix. No email address is stored in any new table.
  - Logs hold the scope and `via` only.
  - Tokens are blanked in uvicorn's access log and in request spans.
  - GA gets no automatic page view on `/unsubscribe` and only a coded `content_type`.
  - Before the fix, a database error in the route logged SQLAlchemy's parameter dump (user id and target). It is now caught inside the span and logged as the class name only.
- **Privacy and data ethics:** clean. No code emails anyone: the default transport is `console`, and no job sends yet. Every message carries From, a reason, a postal address and opt-outs (CAN-SPAM).
- **Destructive or bulky data changes:** none. Migration 119 only adds; it was applied to the local dev DB only.

## Strengths
- Tokens: HMAC-SHA256 with a context prefix, `compare_digest`, one canonical base64 spelling, a length cap. Every changed byte, a forged payload and another secret are tested.
- The footer and headers are added by the builder, so no caller can leave them out. Header injection is refused.
- Every answer, the 400 and 503 included, is a `JSONResponse` with `no-store`. This avoids the app's HTTPException handler, which drops headers.
- The existing follow routes keep working on a database without 119: deferred columns, `eager_defaults=False`, and counts over `SocialFollow.id`. The existing DB test caught the gap during development.
- The DB test covers the account-deletion cascade for every new table, plus the `SET NULL` rule, on real Postgres.

## Findings
### 🔴 Blocking (Critical)
None open. Fixed in this PR:
- `packages/core-lib/src/core_lib/email/message.py` (`build_mime`): `EmailMessage(policy=SMTP)` folds at 78 characters, so the long `List-Unsubscribe` value was written as `=?utf-8?q?…?=` encoded words. Gmail and Yahoo wouldn't see a URI there.
  - Verified by printing the raw header bytes: the token was absent from the raw header.
  - Fix: `SMTP.clone(max_line_length=998)`, with quoted-printable bodies so both parts stay 7-bit.
  - Test: `test_list_unsubscribe_goes_out_as_a_plain_uri_on_the_wire` reads `as_bytes()`.

### 🟡 Should fix (Important, non-blocking)
None open. Fixed in this PR:
- `api/routes/unsubscribe.py`: only `IntegrityError` was caught. Any other `SQLAlchemyError` (for example a database without 119, or a dropped connection) reached the global handlers, which log `str(exc)` including bound parameters, and the request span recorded the exception text.
  - Fix: catch `SQLAlchemyError` inside the span, roll back, log the class name, and return a 503 with `no-store`.
  - Test: `test_a_database_error_is_503_and_logs_no_ids` for GET and POST.

### 🔵 Nits / suggestions (Minor)
- Handled: the view `email_subscription_daily_count` (and 118's `follow_daily_count`, which had the same gap) is now in `RUNTIME_OWNED` and `PII_EXCLUDE_TABLES`. Before, `backup-public` dumped the views without their excluded base tables, and the sync warned about an unclassified object.
- Handled: the partial index `idx_social_follows_notify_on` is now declared in the ORM, so `create_all` databases match the migration.
- Open, documented: `email_subscription_daily_count` counts distinct readers by the day email was turned on. A sum over days counts turn-ons, not readers. A daily "readers on" snapshot needs history the schema doesn't keep. The grain is stated in the migration header. If the owner wants a running total, that is a #3577 change.
- Open: `eslint --max-warnings 0` reports 5 `react-refresh/only-export-components` warnings on `Unsubscribe.tsx`'s exported helpers. Existing pages that export fetchers have the same warnings (`MeetingByVideo.tsx`), and CI doesn't run eslint.
- Open: the Terraform (sender `support`, domain link, SMTP Entra app and role, domain verification) is in the PR body under "Terraform follow-up after #3624", by the coordinator's instruction. #3624 renames the same file. It needs its own PR after #3624 merges.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3576-email-delivery`; body starts `Closes #3576`; the issue has the four parts |
| Conventional Commits | ✅ | `feat(email)`, `fix(email)`, each with the co-author trailer |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `packages/core-lib/src/core_lib/email/`; nothing in `scripts/` |
| dbt for transformations | ✅ | No warehouse transformation; app-owned tables via numbered migration, like 118 |
| Naming | ✅ | No `dim_`/`fact_` names |
| Keys | ✅ | PK on every new table, FKs with CASCADE (SET NULL for `alert_match.email_send_id`), CHECKs on every enumerated column, both unique keys |
| Calendar years | n/a | `period_key` is a real `date` |
| Scope label matches filter | n/a | Not a scoped page |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `follows-and-subscriptions.md`, `analytics-events.md`, `azure-services.md` (local test email, new resource names); no bare angle-bracket words outside code |
| Telemetry and logging | ✅ | Spans `unsubscribe.describe` / `unsubscribe.stop` with scope and `via` only; loguru in the package |
| Tests | ✅ | Every design Tests item for PR 1 is covered (below) |
| Shared libraries | ✅ | core-lib and hosting package tests, plus API dependents, run |

## Test Coverage
Run locally on the branch:
- **core-lib email:** 30 passed (`test_email.py` 21, `test_email_tokens.py` 9). Covers headers, footer, postal address, refusal without each part, header injection, escaping, the raw wire header, the console log holding no `@` or token, and the SMTP STARTTLS/login order.
- **`tests/test_unsubscribe_routes.py`:** 14 passed. Covers:
  - GET describes; POST stops one follow only.
  - JSON, one-click form and multipart bodies; scope `all`.
  - A repeat stop is recorded once; a bad token is a 400 with `no-store`; no secret is a 503; a database error is a 503.
  - caplog holds no `@`, token or target; the access-log filter; the span hook.
- **`tests/db/test_email_and_alerts_db.py`:** 16 passed on real Postgres. Covers 119 run twice, keys, CHECK and FK rejections, unique keys, the view, unsubscribe on Postgres, and the account-deletion cascade.
- **Related suites:** 245 passed in the combined run before the last fix (its one failure was the new wire test, since fixed). The suites are the hosting package, follows, social, response-cache allowlist, data version, `test_follows_db.py` and `test_social_follows_tag_db.py`. Earlier runs on this branch: 268 API tests that import `api.models`/`api.main`, and the oauth and telemetry tests.
- **Frontend:** vitest `Unsubscribe.test.tsx` 9 passed; `tsc --noEmit` clean.
- **Not tested:** a real SMTP send (by design: no real email); a real Gmail one-click (owner step after DNS).

## Verdict
**approve-with-nits.** Both real defects are fixed, each with a test that fails without its fix. Before merge, required CI (Frontend Build, Documentation Build, Backend Tests, API Types) must be green on the head commit. The open nits need no change in this PR.
