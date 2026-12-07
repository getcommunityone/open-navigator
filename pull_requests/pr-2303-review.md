---
pr: 2303
branch: feat/2299-shelter-contact-bronze
title: "feat(shelters): keep the shelter's own contact in bronze, never in gold"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(shelters): keep the shelter's own contact in bronze, never in gold

## Summary
The directory loader now keeps the shelter's own listed contact (name, email, fax) in bronze. Staging exposes it.
The gold mart `homeless_resource` doesn't select it, so the served layer is unchanged. The submitter's user id,
session and IP address and the data-broker `contacts` blob are still never stored, and the tests prove it. This
follows the owner's direction of 2026-12-07 (bronze keeps the full record; gold is the safe layer). It is within
AGENTS.md: staff acting in their role are public, and their official contact may be stored. Approve.

## Scope of Change
- Files changed: 6 (+52 / -19), excluding this review
- Areas touched: packages, dbt_project, web_docs
- Commits:
  - 2213c8f1 feat(shelters): keep the shelter's own contact in bronze, never in gold (#2299)
  - e8e02955 docs(pr-2303): auto-write rubric review [skip review]
- Range reviewed: `14cedf37..e8e02955`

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
- **Fabricated data:** clean. No served path changed.
- **Personal data:** reviewed.
  - What's new is the shelter's listed contact person, email and fax, stored in bronze and staging.
  - These are an organization's published contact details for its role (AGENTS.md "Public role or private person"). The owner asked for them to be kept in bronze.
  - They are not served: `homeless_resource` has no `email`, `contact_name` or `fax` column (checked in the warehouse).
  - Data about the directory's users (`user_id`, `session`, `ip_address`) and the broker-scraped `contacts` blob stay excluded. A test asserts none of those reaches a bronze row.
  - Whether to show a shelter's email to the public is left to #2289 / #2294.
- **Destructive changes:** clean.

## Strengths
- The line between layers is explicit and documented: bronze keeps, gold serves, and the docs page says which.
- `email` is validated and lower-cased in staging, not trusted as written.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Some listed emails are personal-domain addresses (aol, gmail) used by small shelters. That is fine in bronze. When #2289 / #2294 decide whether to serve contact details, prefer the organization's website and phone, and show an email only on the owner's say-so.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2299, four parts; branch `feat/2299-shelter-contact-bronze`; `Closes #2299` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | |
| dbt for transformations | ✅ | Typing in staging |
| Naming / Keys | ✅ | Mart unchanged |
| Docs | ✅ | `homeless-resources.md` updated |
| Tests | ✅ | New test that the contact is kept; existing tests that excluded fields never pass |
| Shared libraries | ✅ | Package tests run |

## Test Coverage
`pytest packages/ingestion/tests/test_shelters.py` passes 11 tests, and `ruff check` is clean.
`dbt build --select stg_shelter_directory__listing homeless_resource` gives PASS=23, ERROR=0. A live re-sweep
writes the new fields: 213 emails in staging early in the run.

## Verdict
approve
