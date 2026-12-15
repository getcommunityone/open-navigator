---
pr: 3794
branch: docs/3766-azure-email-retirement
title: "test(email): prove the move to Resend needs settings only"
author: claude (cloud worker 9)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: test(email): prove the move to Resend needs settings only

## Summary
Adds one unit test showing `core_lib.email` reaches Resend's SMTP by settings alone, and a paragraph in the decision page
naming it. That closes the "settings only" line of #3766's Done when; the real production sign-in stays with the owner,
so the PR says `Refs #3766`. The test fakes `smtplib.SMTP`, so nothing touches the network. Approve.

## Scope of Change
- Files changed: 2 (+67 / -0)
- Areas touched: packages (tests), web_docs
- Commits: bcab097 test(email): prove the move to Resend needs settings only (#3766)
- Range reviewed: `a40d677..bcab097`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (`not-a-real-key` placeholder only, in a test).
- Fabricated data in a served path: clean (test and docs only).
- Personal data: clean.
- Destructive data changes: none.

## Strengths
- Asserts the whole SMTP conversation, the envelope domain and the Reply-To / one-click headers, not just the host.
- Doc states plainly what the test can't show (a real sign-in).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/core-lib/tests/test_email.py`: the `FakeSMTP` class is now repeated in two tests; a shared fixture would
  shorten them. Left as is to keep the change small.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `docs/3766-…`, `Refs #3766`, issue has the four parts |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | test only |
| Docs | Pass | existing page under `web_docs/docs/development/` |
| Tests | Pass | new test |
| Shared libraries | Pass | no library code changed; core-lib email tests run |

## Test Coverage
`pytest packages/core-lib/tests/test_email.py`: 22 passed locally. `ruff check` and `ruff format --check` clean.

## Verdict
approve
