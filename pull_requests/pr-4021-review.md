---
pr: 4021
branch: feat/1063-organization-meeting-mention
title: "feat(dbt): organization_meeting_mention links Tuscaloosa applicants to mdm_organization"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve-with-nits
---

# PR Review: feat(dbt): organization_meeting_mention links Tuscaloosa applicants to mdm_organization

## Summary
Adds a contracted public mart linking applicants and petitioners in Tuscaloosa meetings to `mdm_organization` when
the recorded name is an organization and matches exactly one organization by normalized name, state and city. The
match is deterministic and leaves ambiguous names out. Individuals are filtered out before any match, so no private
person is enriched. Fixture runs behave as intended. Approve with nits; merge waits on the owner's rebuild.

## Scope of Change
- Files changed: 6 ( 6 files changed, 359 insertions(+))
- Areas touched: dbt_project, web_docs
- Commits: aa96d0ef9 feat(dbt): organization_meeting_mention links Tuscaloosa applicants to mdm_organization
- Range reviewed: `2edbf72d5..aa96d0ef9`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean.
- Personal data: the mart keeps only names that read as organizations; an individual applicant never gets a row, so
  nothing about a private person is served or enriched. `evidence` repeats the record's organization name and role.
- Destructive data changes: clean.

## Strengths
- Only single, place-agreeing matches; no fuzzy linking.
- Reuses the repo's own `normalize_org_name` and `classify_name_entity_type`, so the match agrees with MDM.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `classify_name_entity_type` misses organizations without a tell-tale word (e.g. "Druid City Hospital"); those stay
  unlinked. The match rate after the first build will show how many.
- The Tuscaloosa scope is in the SQL; widening it later is a one-line change.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Refs #1063` |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| dbt for transformations | yes | |
| Naming | yes | `state_code` and `state` |
| Keys | yes | PK; FK to mdm_organization; event_person relationship tested (partitioned parent) |
| Docs | yes | new development page |
| Privacy and data ethics | yes | individuals excluded before matching |
| Tests | yes | schema tests; compiled SQL run on fixtures |

## Test Coverage
dbt parse/compile; compiled SQL on local Postgres fixtures; `models.odcs --check`.

## Verdict
approve-with-nits; hold for the owner's dbt rebuild.
