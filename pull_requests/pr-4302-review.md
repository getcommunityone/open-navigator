---
pr: 4302
branch: feat/4294-delete-account
title: "feat(settings): readers can delete their own account, and a hidden name stays hidden"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(settings): readers can delete their own account, and a hidden name stays hidden

## Summary
Adds the account deletion that our privacy policy already promised: a two-step button in Settings and `DELETE /api/me`.
A resident's request to hide their name or remove a quote now outlives the account, with the person cleared. The reviewer
checked the savepoints, sign-in scope, foreign keys, every reader of `speaker_claim.user_id` and migration 132, and found
nothing blocking. The four should-fix points and two nits are fixed in this PR. Verdict: approve.

## Scope of Change
- Areas touched: api, packages/hosting (one migration), web_app, web_docs, tests, pull_requests.
- Range reviewed: `origin/main..HEAD`. The independent review read the first commit; the coordinator checked the fixes.

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- Personal data: the change removes it. The log line names no one.
- Destructive data changes: a reader deletes only their own account, after a second confirmation. Migration 132 changes
  no rows; the owner applies it in production.

## Strengths
- One transaction: any failure deletes nothing. The migration and a deletion are tested on a throwaway Postgres.
- A test fails if a new table names a user without `CASCADE` or `SET NULL`.
- Facebook's deletion callback had the same hidden-name flaw and now shares the function.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
All fixed.
- `api/account_deletion.py`: the missing-table check also matched a missing column, so the steps that keep a hidden name
  could be skipped in silence. It now reads Postgres's `42P01` code, with a test.
- `web_docs/docs/legal/data-deletion.md`: it claimed more than the code does. It now says the name, subject and message
  on a contact form stay, and that obituary requests are separate.
- `api/routes/speaker_claims.py`: a moderator could undo an approved hide after its account was gone. Now 409, with a test.
- `web_app/src/pages/Settings.tsx`: some of the reader's cached data stayed after deletion. The whole cache is cleared.

### ⚪ Nits
- Fixed: the panel didn't mention claimed pages, and it said "nothing was changed" after a 401 or a lost connection, when
  we can't know. It now says that only when the API answered 503.
- Left: pending newsletter sign-ups that differ only in letter case are matched by the stored address.
- Left: an admin can delete their own account like anyone else.
