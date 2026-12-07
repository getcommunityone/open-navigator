---
pr: 2398
branch: feat/2294-get-service-pr
title: "feat(mcp): get_service: official portal, steps and fees for 311 and boat registration"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(mcp): get_service: official portal, steps and fees for 311 and boat registration

## Summary
This is the last of the three owner-approved help tools (#2294). `get_service(place, service)` reads
`GET /api/public-services` (#2379). It returns the official portal, steps, documents, fee wording and phone, with
the page read and the date checked. A state service and a stale row each say so. With no checked source, it answers
`available: false` and points to the government's site. 5 new known-answer tests; 47 pass in the package. Approve.

## Scope of Change
- Files changed: 6 (tool, server registration, tests, three docs pages)
- Areas touched: packages (mcp-server), web_docs
- Commits: 5cde588e feat(mcp): get_service (#2294); merge of origin/main
- Range reviewed: `origin/main..feat/2294-get-service-pr`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
  - Fees come back as the page's words, or null; a test asserts `fees` is null when the page gives none.
  - No link is guessed when there's no row.
- **Personal data:** none. The tool takes a place and a service, and nothing about the person.
- **Destructive data changes:** none.

## Strengths
- The tool never files, pays or submits anything, and the docs and the server instructions both say so.
- Upkeep surfaces in the answer: a row older than a year tells the reader to check the official site.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Coverage is 10 cities and 2 states today. The gaps are listed in `data-sources/public-services.md`.
