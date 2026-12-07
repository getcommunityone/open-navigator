---
pr: 2379
branch: feat/2357-public-service-link
title: "feat(help): public_service_link: official 311 and boat registration links, steps and fees"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(help): public_service_link: official 311 and boat registration links, steps and fees

## Summary
Adds a curated, source-cited table of how to use two owner-approved public services: 311 and boat registration. It's
served by `GET /api/public-services` for the help agent's `get_service` (#2294). The 12 seed rows were read from
official pages on 2026-12-07. Pages that refused automated reads got no row and weren't worked around. The local
build passed 27 of 27 steps. `gold.public_service_link` has 10 local 311 rows across 4 states, and 2,471
boat-registration rows carried onto every city, town and county of AL and GA. The route returns Tuscaloosa's 311 and
Alabama's boat registration. Boston boat registration returns "no checked source". Approve.

## Scope of Change
- Files changed: 13 (seed and schema, mart and schema, ODCS contract and data product, publish macro, API route and
  registration, tests, docs)
- Areas touched: dbt_project, api, tests, web_docs
- Commits: 7dd0688e feat(help): public_service_link (#2357); merge of origin/main
- Range reviewed: `origin/main..feat/2357-public-service-link`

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
  - Every row has an official `source_url` and `checked_date`.
  - `fees_text` is empty where the page gives no fee, never an estimate.
  - Steps follow the page's wording closely, not word for word; the docs say so.
- **Personal data:** none. Phone numbers and emails are official office lines.
- **Destructive data changes:** none. The changes are a new seed, a new mart and a new public view (local publish only).

## Strengths
- PK `md5(jurisdiction_id|service)` and FK to `jurisdictions` are enforced, as the data rules require.
- A row older than 365 days is flagged `stale` in the API, so upkeep shows up in answers.
- A place with no row gets a plain "no checked source", never a guessed link.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The Alabama boat row has thin steps because ALEA's pages give almost none. Re-check when ALEA publishes more.
- MA and WA boat registration and five cities wait for a person to read the pages that refused automated reads.
