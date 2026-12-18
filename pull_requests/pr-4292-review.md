---
pr: 4292
branch: feat/4290-text-alerts-page
title: "feat(alerts): public text alerts page, consent links and policy wording for carrier registration"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(alerts): public text alerts page, consent links and policy wording for carrier registration

## Summary
Adds `/text-alerts`, a public page that shows the text alert sign-up to readers and phone-carrier reviewers without an
account. The consent wording now names the messages, frequency, rates, STOP and HELP, and links to the terms and privacy
policy. Both legal pages now cover texts, and a new page holds the registration wording for the owner. The reviewer
checked every promise against the code and found nothing blocking. Its two should-fix points and its wording nits are
fixed in the review commit. Verdict: approve.

## Scope of Change
- Areas touched: web_app, web_docs, pull_requests. No API, table, job or response field changes.
- Commits: a2923e2ad feat(alerts): public text alerts page, consent links and policy wording; the review commit (this
  file and the fixes named in Findings)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The page shows no number, code or meeting; the samples use square brackets; `(205) 555-0100` is
  the existing input hint.
- Personal data: clean. The previews are inert and their handlers do nothing. Nothing is stored or logged.
- Destructive data changes: none.

## Strengths
- The page draws the real Settings view, so a reviewer sees what readers get and the two can't drift.
- `TEXT_CONSENT_VERSION` moved with the wording, so each consent points at the words that were shown.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `web_app/src/pages/TextAlerts.tsx`: the opening said "at most one a day" of every text, leaving out confirm codes.
  **Fixed:** "at most one alert a day ... plus a code each time you ask for one", with a test.
- `web_docs/docs/legal/privacy-policy.md`: it didn't say the record of days texted stays after STOP. **Fixed** in section
  10.3.

### 🔵 Nits / suggestions (Minor)
- Privacy policy: "only" left out answering replies and refusing a number on two accounts; section 6.5 read awkwardly
  beside 6.2 and 6.3. **Fixed.**
- The page said the switch "doesn't show in Settings", which isn't so for a reader who already has a number. **Fixed:**
  "Settings doesn't offer them".
- Browsers without `inert` (Safari before 15.5, Firefox before 112) let someone type in a preview. Nothing is sent.
  Accepted.

Found outside this PR: the legal pages promise self-service account deletion that isn't built (#4294). STOP also deletes
the proof of consent, which is the owner's choice (noted on #3783).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4290, story CIV-6.9 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | New page under `web_docs/docs/development/`; provider decision and alerts design updated |
| Tests | Yes | New page test; consent test extended |

## Test Coverage
`tsc --noEmit`, `eslint` on the changed files and `vite build` were clean. Vitest passed for the page and the Settings
panel. The built page was opened in Chrome at 390 and 1280 px: no sideways scroll, no page errors, and nothing inside the
previews takes focus. The documentation build is left to CI.

## Verdict
Approve.
