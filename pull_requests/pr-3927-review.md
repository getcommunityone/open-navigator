---
pr: 3927
branch: feat/3243-obituary-submit-route
title: "feat(obituaries): family submission route and admin moderation queue API"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: api-specialist subagent and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(obituaries): family submission route and admin moderation queue API

## Summary
First slice of #3243: the public family submission route and the admin moderation routes. A notice is saved as
`pending_review` after `redact()` writes the served copy; nothing is saved unless `rights_confirmed` is the JSON value
true; a honeypot and a per-IP rate rule guard the form. Admins list the queue and approve, reject or archive. The
subagent found two should-fixes (a moderator's edit skipped the privacy check; no row lock on the status check), both
fixed in the second commit with a test. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 7 (api route, route registration in `api/main.py` and `api/app.py`, tests, two docs, this review)
- Areas touched: api / web_docs
- Range reviewed: `origin/main..feat/3243-obituary-submit-route`

## CI Status
| Check | Status |
|---|---|
| Backend Tests | read on the head commit before merge |
| Frontend Build, API Types, Documentation Build | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No served numbers; test notices are written for the tests and live only in tests.
- Personal data: `submitter_email` is in no response model or log line; `submitted_text` only in the admin queue. The
  422 handler returns field, message and type, not the input. Reviewer stored as `user:<id>`, not an email.
- Destructive data changes: none. Nothing is deleted; reject and archive set `archived`.

## Strengths
- `StrictBool` plus a validator makes "true" strings, 1 and missing values a 422, with the table CHECK behind it.
- Admin gating at router level; tests cover the anonymous case.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed: `api/routes/obituaries.py` `_moderate`: a moderator's `obituary_text` was saved without the privacy check.
  Now `redact()` runs on the edit and the flags are refreshed (test
  `test_a_moderators_edit_goes_through_the_privacy_check`).
- Fixed: the status check ran without a row lock. Now `db.get(..., with_for_update=True)`.
### 🔵 Nits / suggestions (Minor)
- Reject and archive both store `archived`; only `removed_at` tells them apart. Intended (the CHECK allows three
  statuses) and written as a decision in `obituary-module.md`.
- A whitespace-only `full_name` is refused by the model validator, so the 422's `loc` is the body, not the field.
- `B008` (`Depends` in defaults) matches every other route in `api/routes/`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name, Refs | Yes | `feat/3243-...`, `Refs #3243` (first slice) |
| Conventional Commits | Yes | |
| Privacy (AGENTS.md) | Yes | private fields never served |
| Docs with the change | Yes | `obituary-module.md`, `rate-limits.md` |
| Admin pages in agile-navigator | Yes | API only; the screen is left for agile-navigator |
| OpenTelemetry spans | Yes | one span per route |

## Test Coverage
`tests/test_api_obituary_submit.py`, 25 tests: pending status and checked text, rights 422 cases, bad input, honeypot,
CC0, queue contents without email, approve, moderator edit redaction, reject, archive, 404/409, admin-only, rate rule.
Local: `pytest tests` 3075 passed, 93 skipped before the fix commit; the obituary tests (35) pass after it.

## Verdict
approve-with-nits. Merge once the required checks are green.
