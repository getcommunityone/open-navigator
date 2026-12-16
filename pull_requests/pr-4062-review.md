---
pr: 4062
branch: feat/3243-obituary-submit-form
title: "feat(obituaries): family submission form at /obituaries/submit"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(obituaries): family submission form at /obituaries/submit

## Summary
Adds the public form at `/obituaries/submit` over the already-merged `POST /api/obituaries/submit`. It shows the
required rights checkbox and the plain-words privacy note, defaults to CC BY 4.0, passes the honeypot through, checks
the API's own rules before sending and reports 429/422/outage plainly. The field names match `ObituarySubmit` in
`api/routes/obituaries.py` (`service_details` nested, `rights_confirmed` sent as the JSON value `true`).
Verdict: approve.

## Scope of Change
- Files changed: 5 (+~430 / -0)
- Areas touched: web_app / web_docs
- Commits: c155059 feat(obituaries): family submission form at /obituaries/submit
- Range reviewed: `a598a82..c155059`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean; no figures served.
- Personal data: clean. The email goes only in the POST body; the span has no form field; nothing is kept in browser
  storage.
- Destructive data changes: none.

## Strengths
- Client checks mirror the server's validators (future death date, birth after death, `https://` livestream, state
  code), so people see the problem by the field.
- The honeypot is hidden with `aria-hidden` and `tabIndex=-1`, so keyboard and screen-reader users never reach it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The page isn't linked from navigation; intended until the public obituary pages ship (stated in the docs).
- `age` from the API model isn't on the form; the dates carry it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3243-…`, `Refs #3243`; issue has the four parts |
| Conventional Commits | Yes | co-author trailer |
| No fabricated data | Yes | |
| Privacy and data ethics | Yes | the note states the redaction rules; email private |
| Docs | Yes | `obituary-module.md` section |
| Telemetry and logging | Yes | `withSpan('obituary.submit')`, no attributes from the form |
| Tests | Yes | `ObituarySubmitPage.test.tsx` |

## Test Coverage
`npx vitest run src/pages/ObituarySubmitPage.test.tsx` (6 passed), `npx tsc --noEmit` clean, eslint clean.

## Verdict
approve: merge once the required checks are green.
