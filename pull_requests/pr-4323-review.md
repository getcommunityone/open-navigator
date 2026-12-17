---
pr: 4323
branch: feat/4312-who-governs-finder
title: "feat(web_app): find who governs you by address, ZIP or location, and never store the address"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(web_app): find who governs you by address, ZIP or location, and never store the address

## Summary
"Who governs my address?" takes a street address, a ZIP code or the device's location, and says before the box that we
don't store the address. The lookup moved from a link to a request body, and a failed lookup records only the error's type.
The reviewer tried to prove the promise false, following an address and a point through the browser, the API, its logs and
its traces, and found no way. The should-fix points were a ZIP in the crash log and wording; all are fixed. Verdict: approve.

## Scope of Change
- Areas touched: api, web_app, web_docs, tests, pull_requests. No table, job or migration.
- Breaking: the `GET` forms of `/api/governing-body` and `/api/governing-body/officials` are gone. Nothing in the repo
  called them except the page changed here.
- Range reviewed: `origin/main..HEAD`. The independent review read the first version; the coordinator checked the fixes.

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Test rows use made-up places.
- Personal data: the change removes two ways an address could be kept (the link and the error's text).
- Destructive data changes: none.

## Strengths
- The privacy test runs the real Census call against a stand-in server for each kind of failure. With the old line put
  back, 8 of its cases fail.
- Every request was recorded in Chrome: the address is in one `POST` body, no link and no browser storage.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
All fixed.
- `api/main.py`: the 500 handler logged the ZIP lookup's path, ZIP included. It is masked now, with a test.
- `WhoGovernsPage.tsx`: the promise said everything goes to the Census Bureau, but a ZIP doesn't. The page says so now.
- `governing-bodies.md`: two headings still showed the `GET` forms.

### ⚪ Nits
- Fixed: a town's clearer name ("Monroe (town)"), a browser with no location support, an address of only spaces, and the
  privacy policy naming our logs.
- Not a problem: a ZIP with a county but no city or town would read as unknown. The local table has no such ZIP.
- Left: a ZIP is still in the link of `GET /api/lookup/zip/{zip}`, as it was. It is masked in our logs and traces.
