---
pr: 4006
issue: 3243
verdict: approve-with-nits
---

# PR #4006 review

Reviewed against `.claude/review-rubric.md`, with an independent read-only API reviewer.

## Summary
Adds the family removal request (`POST /api/obituaries/{id}/removal-request`), the admin queue with one-click archive
or dismiss, and `hosting.retention.obituary` (emails, and the request's reason, cleared after 90 days). Route order,
rate-limit scope, privacy and SQLAlchemy use were checked and hold. Verdict: approve-with-nits.

## Scope of Change
`api/models.py` (new `obituary_removal_request` table), `api/routes/obituaries.py`, `api/main.py` (rate-limit rule),
`packages/hosting/src/hosting/retention/obituary.py`, tests, `web_docs/docs/development/obituary-module.md`.

## CI Status
Read on the head commit before merge; all required checks must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
No secrets or fabricated data. Email and reason are private: admin-only responses, never logged; the public answer
is constant, so it can't be used to test a submitter's email (`compare_digest`). Retention clears them at 90 days.
No data is deleted; the retention job is not scheduled (owner step).

## Strengths
- No route conflicts: admin routes have distinct segment counts; `/api/obituaries/` only covers the two public routes
  and the longer submit rule still wins.
- A new table rather than altered columns, matching how the API creates tables (`create_all`).

## Findings
- 🟡 (fixed) Unlimited requests per notice: a repeat while the same email's request is open now saves nothing.
- 🟡 (fixed) The free-text reason outlived the email; retention now empties it too.
- The reviewer flagged `api.types.ts` lacking the new routes. The API Types check regenerates the file and only
  type-checks consumers, and no frontend calls these routes yet (the admin screen lives in agile-navigator), so this
  is not a failure.

## Nits
- An unknown id is a 404, which reveals whether a random UUID exists; low risk, documented.
- The `/api/obituaries/` rule would also throttle a future route under that path; the comment says so.

## Repo-Rule Compliance
Branch `feat/3243-obituary-removal-request`, `Refs #3243`, Conventional Commits, governed doc updated, new CLI is a
package module, no dbt change, no agent-rule change.

## Test Coverage
`tests/test_api_obituary_submit.py` and `packages/hosting/tests/test_obituary_retention_3243.py`: 39 passed locally.

## Verdict
approve-with-nits
