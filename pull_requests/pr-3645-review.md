---
pr: 3645
branch: feat/3577-weekly-email
title: "feat(email): weekly place paper email for followed places"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: read-only reviewer subagent (general-purpose, rubric + AGENTS.md + CLAUDE.md), findings verified by the coordinator
verdict: approve-with-nits
---

# PR Review: feat(email): weekly place paper email for followed places

## Summary

This PR builds #3577, pull request 2 of the weekly email design.

- A new place follow turns that place's weekly email on and says so (`weekly_email`).
- `PUT /api/follows/notify` turns it off or on again.
- The place page and Settings → Following show the server's setting as a switch, and the follow button promises the email before the click.
- The job `python -m core_lib.notify.weekly_email` sends one email a week per reader, built only from served edition lines. It claims the send in the same transaction as the send, retries a failed send once (new migration 121, `email_send.attempts`), keeps to Azure's limits and logs counts only.
- A manual, dry-run-by-default job runs it in the weekly-edition workflow.

The reviewer found nothing Critical. Two Important findings and five Minor ones were verified and fixed on the branch. The rest are recorded below for the owner. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 24 (+2,641 / -37, excluding the generated `web_app/src/lib/api.types.ts`), before the review fixes.
- Areas touched: api / web_app / web_docs / packages (core-lib, hosting migration) / ci (workflow).
- Commits:
  - e02dfb701 feat(api): weekly email on for new place follows and PUT /api/follows/notify
  - 9f84059ff feat(email): weekly place paper email job and its workflow job
  - 322b53cbc feat(web): weekly email line on the place follow button and on/off switches
  - 861b29000 docs(email): weekly place paper email as built
  - the review-fix commit that adds this file
- Range reviewed: `1a8f4e784..861b29000`. The fixes were re-verified locally.

## CI Status
| Check | Status |
|---|---|
| Backend Tests (Python) | pass (on 861b29000) |
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL | pass |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
  - The automated rubric bot (#648) flagged the credentialed-URL pattern on 861b29000. The match was a fake URL with
    a user and password in `packages/core-lib/tests/test_weekly_email.py` (`u:p@db.example.test`), used only to test
    URL parsing. The test now uses URLs without credentials, and the changed lines no longer match the pattern.
  - The workflow reads credentials only from `${{ secrets.* }}`.
  - `.env.example` leaves the values empty.
  - The PR adds no tokens and no credentialed URLs.
- **Fabricated data:** clean.
  - Email lines are copied from served `weekly_edition_item` rows.
  - A line without a title or without an http(s) link is dropped.
  - A quiet place gets "no meetings recorded this week".
  - There are no summaries (model text) and no transcript passages.
- **Personal data:**
  - `email_send` holds no address, and the address is read from `"user".email` at send time.
  - Logs, spans and GA carry no address, token or user id; tests check `caplog` for `@`, `token=`, the secret and the DSN.
  - Two exposures found in review are fixed:
    - a database error inside a claim could print a user id (finding 1);
    - `ONLY_USER` and `SMTP_USER` showed in Actions log headers (finding 6).
  - The postal address in the workflow is the public business address the design gives.
- **Destructive changes:** none. Migration 121 only adds a column and a CHECK, and is safe to run twice.

## Strengths
- The claim re-reads the reader's places inside the transaction, so a stop that arrives during a run takes effect before that send.
- `attempts` (migration 121) makes "retried once" exact instead of retrying forever.
- Database and SMTP errors are logged by class name only throughout.
- The 404 from `PUT /api/follows/notify` keeps `Cache-Control: no-store`. It is built as a JSONResponse, because the app's HTTPException handler drops headers.
- The switch shows nothing until the server's setting is known.
- Dry run is the default in the CLI and in the workflow, and the workflow job runs only by hand.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Fixed.** `packages/core-lib/src/core_lib/notify/weekly_email.py`, `_send_one`: an account deleted during a run.
   - **What was wrong:** the claim's insert broke the foreign key. Nothing caught asyncpg's `ForeignKeyViolationError`, whose text includes `Key (user_id)=(N)`, so the run stopped with a traceback in the public Actions log.
   - **How it was verified:** traced in the code. asyncpg adds the DETAIL line to the error text.
   - **Fix:** `_send_one` now catches `asyncpg.PostgresError`, logs only the class name and skips that reader. `_main` turns any other database error into a class-name-only exit.
   - **Test:** `test_an_account_gone_during_the_run_is_skipped_with_no_id_logged`.
2. **Fixed.** `tests/db/test_weekly_email_db.py`, the parallel-claim test.
   - **What was wrong:** it passed an empty `weeks`, so it would have passed even with no claim at all.
   - **Fix:** it is now a true two-connection test. One connection holds an uncommitted claim. The other run's insert is shown to wait, then gets nothing, and the fake transport stays empty.
   - **Control:** `test_without_a_claim_held_the_reader_gets_the_email` shows that the same call sends when no claim is held.

### 🔵 Nits / suggestions (Minor)
3. **Recorded for the owner.** Retries, and readers left at the hour's limit, go only when the job runs again for the same `--week`. Left out, `--week` means the last full week, which moves on each Monday.
   - **Done here:** the summary line now says "Run again with --week …" when that is needed. The design's "As built" section states the gap.
   - **Left to the owner:** how the rerun happens (a second scheduled run with the week set, or the job waiting out the limit). Decide before the Monday schedule is approved.
4. **Fixed.** `web_app/src/lib/follows.ts`, `useFollowNotify`:
   - **What was wrong:** a notify cache filled by another page beat Settings' fresher list value.
   - **Fix:** the order is now: this switch's own click, then the page's value, then the follow read here.
   - **Test:** added.
5. **Fixed.** `WeeklyEmailSwitch.tsx`:
   - **What was wrong:** `disabled` while saving dropped keyboard focus.
   - **Fix:** it now uses `aria-disabled` and ignores clicks while busy.
   - **Test:** added.
6. **Fixed.** `.github/workflows/weekly-edition.yml`:
   - **What was wrong:** `ONLY_USER` (job-level env) and `SMTP_USER` (a repository variable, not masked) showed in log headers.
   - **Fix:** `ONLY_USER` is now set on the one step that uses it, and `SMTP_USER` is a secret.
7. **Fixed.** `weekly_email.py`, the `EmailRefused` handler:
   - **What was wrong:** a bad `EMAIL_FROM` or `EMAIL_REPLY_TO` would have marked every reader failed. A newline in a place name had the same effect, through the stop link label.
   - **Fix:**
     - From and Reply-To are now checked once at the start.
     - Place names and titles are collapsed to one line.
     - The log line is neutral.
   - **Test:** `test_a_malformed_address_is_stored_as_failed_and_not_logged`.
8. **Open (test gap).** The vitest tests render static markup only, because the repo has no testing-library or jsdom. The click path of `useFollowNotify` is covered through its parts: `setFollowNotify`, `reportNotify`, `reportSubscribe` and the cache precedence.
9. **Fixed (pre-existing).** `api/routes/social.py`, `_commit_follow_idempotent` and `_commit_unfollow`: they logged SQLAlchemy error text, which quotes the bound parameters (the user id). They now log the class name only. This mattered more now, because a place follow on a database without migration 120 would hit that log.

Design trade-off, not a defect: the claim, the send and the record share one transaction. A crash after Azure accepts a message, but before the commit, can send that email twice. Committing the claim first would turn that duplicate into a lost email. The "As built" section states this.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3577-weekly-email`; body starts `Closes #3577`; the issue has all four parts. |
| Conventional Commits | Yes | Every commit has a co-author trailer. |
| No fabricated data | Yes | See scans. |
| New Python in `packages/` | Yes | `core_lib.notify.weekly_email`, a `python -m` CLI; nothing in `scripts/`. |
| dbt for transformations | Yes | The job reads served edition tables; no transformation in Python. |
| Naming | n/a | |
| Keys | Yes | Migration 121 adds a named CHECK; tables keep their PKs and FKs. |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Design "As built (#3577)", follows-and-subscriptions, analytics-events. |
| Telemetry and logging | Yes | Span `follows.set-notify` (type and setting only); the job logs with loguru, counts only. |
| Tests | Yes | See below. |
| Shared libraries | Yes | All of `packages/core-lib/tests` and its API dependents were run. |

## Test Coverage
- **Backend:**
  - `tests/test_follows_routes.py` (opt-in on a new place follow; a pre-120 follow stays off; PUT notify on, off and 404; leader 422).
  - `tests/db/test_follows_db.py` (the same on Postgres, plus the `settings` stop event recorded once).
  - `tests/db/test_weekly_email_db.py` (15 tests: dry run writes nothing; no email when all places are quiet; one email for several places with only served fields; a rerun sends nothing; a parallel claim waits and sends nothing; a failed send is retried once; a retry that succeeds; only-user; the hour's limit and resume; spacing; a stop during the run; a malformed address; an account gone during the run; no `@`, token, secret or DSN in the logs).
  - `packages/core-lib/tests/test_weekly_email.py` (13 offline tests).
  - Only the fake transport is used; nothing touches the network.
- **Web:** `WeeklyEmailSwitch.test.tsx` (14 tests) and `FollowTargetButton.test.tsx`; the full `npm test` (2823) passed before the review fixes; `npx tsc --noEmit` is clean.
- **Run locally after the fixes:** the backend sets above passed (67 in the touched files). Vitest for the touched components: 30 passed.

## Verdict
approve-with-nits. Nothing blocking remains. Finding 3 (how a rerun of the same week happens) is an owner decision before the Monday schedule. Finding 8 stays open until the repo has a DOM test library.
