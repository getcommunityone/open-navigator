---
pr: 2397
branch: feat/2288-womenshelters
title: "feat(shelters): load womenshelters.org listings into bronze and homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(shelters): load womenshelters.org listings into bronze and homeless_resource

## Summary
Adds a resumable, polite crawler for womenshelters.org that lands raw listing pages in bronze. It also adds a staging
model and a `womenshelters` branch in `homeless_resource`, with a city-name placement fallback (`placed_by`) for rows
that have no point. The full crawl landed 1,453 listings in all 50 states and DC. The dbt build passed 23 of 23.
1,309 rows are placed by city name, and 579 domestic violence programs keep their location withheld. Approve.

## Scope of Change
- Files changed: 10 (loader, tests, staging model and schemas, mart and schema, ODCS contract, docs)
- Areas touched: packages (ingestion), dbt_project, web_docs
- Commits: 5a39bffa feat(shelters): load womenshelters.org listings (#2288); merge of origin/main
- Range reviewed: `origin/main..feat/2288-womenshelters`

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
- **Fabricated data:** clean. Every row is a fetched listing page, with its source URL.
- **Personal data:** clean.
  - Visitors' questionnaire answers, comments and comment-form fields are never read (unit-tested).
  - Only the organization's own fields are kept, and the gold table serves no emails.
  - Domestic violence programs are served without address or coordinates.
- **Scraping rules (AGENTS.md):** followed.
  - The crawler reads only the paths robots.txt allows, and no terms page forbids collection.
  - It sends one request every 2 s, identified as `open-navigator`, and stops on a 403 or 429.
  - It uses no proxy or disguised identity.
  - Street addresses are images meant to prevent copying; they are not decoded.
- **Destructive data changes:** none. Bronze rows are upserted, never deleted.

## Strengths
- The city-name fallback places a row only on a unique (city, state) match, so an ambiguous name stays unplaced
  rather than guessed.
- Progress is saved, so a stopped crawl resumes.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- 144 listings aren't placed in a jurisdiction (the city name is ambiguous or unknown). They're still findable by state.
