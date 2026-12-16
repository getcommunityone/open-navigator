---
pr: 4063
branch: feat/3783-settings-text-switch
title: "feat(alerts): text alerts switch in Settings → Following"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve
---

# PR Review: feat(alerts): text alerts switch in Settings → Following

## Summary
Adds the Texts panel to Settings → Following: off by default, says what the reader gets and how to stop, asks for a US
number under the consent wording, confirms it with the texted code, and deletes the number when turned off.
`GET /api/me/phone` gains `can_text` (only with `TEXT_TRANSPORT=twilio`), and the panel stays hidden while it is
false for a reader with no number. The reviewer's two nits (a brief flash of the off state after the code was sent,
and a "Send a new code" button that did nothing while texting is unavailable) are fixed in the second commit with a
test. Verdict: approve.

## Scope of Change
- Files changed: 8 (+~540 / -8)
- Areas touched: api, web_app, web_docs, tests, pull_requests
- Commits: 43253ae feat(alerts): text alerts switch in Settings → Following; the review commit (this file and the two nit fixes)
- Range reviewed: `a598a8200..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read on the head commit before merge |
| Documentation Build | read on the head commit before merge |
| Backend Tests | read on the head commit before merge |
| API Types | read on the head commit before merge |
| PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No Twilio value; `can_text` reads only `TEXT_TRANSPORT`.
- Fabricated data: clean. The panel shows only the server's state; the number field's placeholder is an input hint.
- Personal data: clean. The number is sent once and cleared; the page holds only its last two digits; no number or
  code reaches a log, span, analytics event or URL (checked in `phone.ts`, `TextAlertsPanel.tsx`, and the API client,
  which logs URLs only).
- Destructive data changes: none.

## Strengths
- Consent wording sits directly above the button that agrees to it, and `consent_version` is a constant to bump when
  the wording changes.
- Hiding the panel until a real transport exists avoids asking readers for a code that can't arrive.
- Error wording maps every status the phone routes return (400 with tries left, 404, 409, 410, 422, 429, 502).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Fixed: `TextAlertsPanel.tsx` `sendNumber.onSuccess` set the code step before the refetch, so a new reader briefly saw
  the off state. It now sets an unconfirmed number in the cache at once, then refetches.
- Fixed: with `can_text` false and an unconfirmed number, "Send a new code" did nothing. It is now not offered
  (`canText` prop; test added).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3783-…`, `Refs #3783` (owner steps remain); the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | API route change only |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | No table change |
| Calendar years | n/a | |
| Scope label matches filter | n/a | Settings, not a scoped list |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `weekly-email-and-alerts-design.md` ("Texts") |
| Telemetry and logging | ✅ | Calls go through the traced API client; no new log carries personal data |
| Tests | ✅ | 2 new pytest cases (parametrized), 14 vitest |
| Shared libraries | ✅ | No `packages/` change; `core_lib.sms.TextSettings` only imported |

## Test Coverage
Local: `pytest tests/test_phone_routes_3783.py tests/test_twilio_incoming_3783.py` (66 passed);
`npx vitest run src/components/settings/TextAlertsPanel.test.tsx src/components/WeeklyEmailSwitch.test.tsx` passed;
`npx tsc --noEmit` and eslint clean. No DOM test environment in the repo, so clicks are covered through the pure
`textPanelMode` rule and static renders of each state.

## Verdict
approve: merge once the four required checks are green.
