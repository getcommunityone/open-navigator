---
pr: 4053
branch: feat/2897-place-care-links
title: "feat(help): place page shows where to check ER and clinic waits"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(help): place page shows where to check ER and clinic waits

## Summary
Adds the place-page half of #2897 phase 1: on the "Get help here" Health care tab, a "Check a wait or book a visit"
block reads `GET /api/help/care-links` and lists each facility's hand-checked links with their checked dates. The 911
notice is the first line in every state (loading, failure, unpublished, empty, filled). It sends only the place and
invents nothing. Tests cover each state and the link safety helper. Verdict: approve.

## Scope of Change
- Files changed: 5 (+~230 / -3)
- Areas touched: web_app / web_docs
- Commits: 6eb7d56 feat(help): place page shows where to check ER and clinic waits
- Range reviewed: `a598a82..6eb7d56`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The only constants are the notice texts, which match the API's; the phone numbers and URLs
  are in the test file only.
- Personal data: clean. The request carries `jurisdiction_id` only; nothing is stored.
- Destructive data changes: none.

## Strengths
- The notice can't go missing: it falls back to the constant before the API answers.
- `careHref` refuses non-http(s) targets and digit-less phones, so a bad seed row can't become a `javascript:` link.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `CareLinks.tsx`: the notice constants duplicate the API's strings; if the API wording changes, the fallback shown
  before load would differ until the answer arrives. Acceptable: the API's text replaces it once loaded.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2897-…`, `Refs #2897` (a slice); the issue has all four parts |
| Conventional Commits | Yes | with co-author trailer |
| No fabricated data | Yes | empty and unavailable states are explicit |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Scope label matches filter | Yes | title names the place; the tag is in `?help=` |
| Docs | Yes | `help-agent-design.md` section added |
| Telemetry and logging | Yes | `withSpan('care_links.load')` |
| Tests | Yes | `CareLinks.test.tsx` would fail without the component |

## Test Coverage
`npx vitest run src/components/place/` (19 passed), `npx tsc --noEmit` clean, eslint clean on changed files.

## Verdict
approve: merge once the required checks are green.
