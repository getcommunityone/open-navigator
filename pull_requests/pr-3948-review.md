---
pr: 3948
branch: feat/2897-care-links-api
title: "feat(api): care links for ER waits and open appointments, 911 notice first"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: api-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(api): care links for ER waits and open appointments, 911 notice first

## Summary
This PR adds `GET /api/help/care-links`, the API half of #2897 phase 1. For each facility in a place, it returns the
wait, check-in, booking and phone links that facility publishes, with the 911 notice and "not medical advice" on every
answer. A facility that only has a phone gets the phone fallback. Until the table is published the route says the
links aren't loaded, and it never makes one up.

The reviewer found one Important issue: a real database error gave a bare 500 with no notice. It is fixed in
b866a01. The seed, the dbt model and the MCP half are listed as remaining on #2897; this PR says `Refs`, not
`Closes`.

## Scope of Change
- Files changed: 4 (a new route and its test, the app registration, web_docs)
- Areas touched: api, tests, web_docs
- Commits:
  - a5a79a8 feat(api): care links for ER waits and open appointments, 911 notice first
  - b866a01 fix(api): care links keep the 911 notice when the database fails
- Range reviewed: `origin/main...b866a01`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. No link or phone number is served from code. The test values (`example.org`, 555
  numbers) are only in the test file. With no table, the route answers `available: false`.
- **Personal data:** clean. Only the place and the kind go on the span. There is no portal login, nothing about a
  reader's health is taken, and no care search is tied to a person.
- **Destructive data changes:** clean. The change is read-only SQL.

## Strengths
- The SQL is parameterised, and the 180-day rule is applied again in the route, so a stale row can't be served.
- The 911 notice is a model default, so every answer carries it, including errors (after b866a01).
- The `/api/help` prefix doesn't collide with any existing route.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in b866a01.** `api/routes/care_links.py`: any database failure other than a missing table raised a 500,
  with no 911 notice. It now answers 200 with `available: false` and the notice, logged and recorded on the span.
  Covered by `test_other_errors_still_carry_the_911_notice`.
- **Tracked on #2897:** the dbt seed and model (PK, FKs, 180-day and third-party exclusions, dbt tests) and the MCP
  `get_service` links. Both are listed under "Still open" in the PR body and in the doc. They stay on #2897 because
  it remains open (`Refs`).

### 🔵 Nits / suggestions (Minor)
- Facilities are grouped by `(facility_name, ccn)`. Two same-name clinics with no CCN in one place would merge.
  The seed's `facility_care_link_id` could carry a facility key when the model is built.
- The response adds `label`, `fallback`, `available`, `not_medical_advice` and `note` to the contract. They are
  recorded in the doc.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2897-…`; `Refs #2897`; the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Privacy (AGENTS.md) | ✅ | No reader data, no portal login |
| Docs | ✅ | `help-agent-design.md`, "Wait times and availability (#2897)" |
| Telemetry and logging | ✅ | OpenTelemetry span, loguru |
| Tests | ✅ | 7 tests |

## Test Coverage
I ran `tests/test_api_care_links_2897.py` locally (Python 3.11): 7 passed. `from api.app import app` registers the
route, and `python -m models.odcs --check` passes.

## Verdict
**approve-with-nits.** Merge once the required checks are green.
