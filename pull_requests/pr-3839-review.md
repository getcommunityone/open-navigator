---
pr: 3839
branch: feat/3783-text-send-module
title: "feat(alerts): add core_lib.sms sending module with console, fake and Twilio transports"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(alerts): add core_lib.sms sending module with console, fake and Twilio transports

## Summary
First slice of #3783: a `core_lib.sms` package that builds and sends one text through a console (default), fake or
Twilio transport, plus Twilio's incoming-signature check. It follows the shape of `core_lib.email`, sends nothing by
default, never logs a number or body, and is tested with no network. No tables, routes, job or UI yet; the PR says so
and the design doc lists what remains. Verdict: approve.

## Scope of Change
-  9 files changed, 620 insertions(+)
- Areas touched: packages (core-lib), web_docs, .env.example
- Commits: 799b2fd feat(alerts): add core_lib.sms sending module with console, fake and Twilio transports
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Test values are dummies (`ACtest0000`, `key-secret`, Twilio's public doc token `12345`).
- Fabricated data in a served path: clean (no served path).
- Personal data: clean. Test numbers are in the 555-01xx fiction range; logs are asserted to hold no number or body.
- Destructive data changes: none.

## Strengths
- Refuses at construction: non-E.164 numbers, no STOP wording, over 3 segments.
- Signature check verified against Twilio's documented example vector; constant-time compare; False on a missing token.
- `TEXT_MONTHLY_LIMIT` unset means none, so a missing setting can't run up a bill.

## Findings
### 🔴 Blocking (Critical)
- Fixed on the branch: the first commit added a `core_lib/text/` package, which shadows the existing
  `core_lib/text.py` (`slug_snake_case`, `place_name_sql`, imported by the API and scrapers). Found in review by
  grepping for `core_lib.text` imports; the package is now `core_lib/sms/`. Verified with the full core-lib suite and
  `from core_lib.text import slug_snake_case`.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `transports.py`: `TwilioTransport` opens a new `httpx.Client` per text when none is passed. Fine at one text per
  reader a day; the job slice can pass a shared client.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #3783 |
| New Python in packages/, not scripts/ | Yes | `packages/core-lib` |
| Loguru logging | Yes | |
| Docs with the change | Yes | `weekly-email-and-alerts-design.md` "Texts" |
| Privacy: no number/body in logs | Yes | tested |
| No paid API use | Yes | Twilio mocked |

## Test Coverage
`packages/core-lib/tests/test_sms.py` (settings, E.164, STOP rule, segments, fake/console/mocked Twilio, failures,
log privacy, signature). Ran it with `test_email.py`: 40 passed. Ruff clean.

## Verdict
approve.
