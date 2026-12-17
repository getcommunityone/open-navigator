---
pr: 4181
branch: docs/4168-admin-data-db-security
title: "docs(development): design admin-only tables secured in the database"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (cloud worker 3)
verdict: approve
---

# PR Review: docs(development): design admin-only tables secured in the database

## Summary
A design page, no code. It proposes a private `ops` schema for admin-only tables in `open_navigator`, group roles
for the public API, the admin API and agile-navigator's review tools, row-level security on readers' own rows, and an
order of work split into #4169 to #4173. It records the owner's 2026-12-17 choice of a separate admin-only API. Nothing
is applied to any database. Verdict: approve.

## Scope of Change
- Files changed: 2 files changed, 154 insertions(+)
- Areas touched: web_docs
- Commits: 6e319fd75 docs(development): design admin-only tables secured in the database
- Range reviewed: `77d3953d6..6e319fd75`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge (new page, relative links to existing pages) |
| Backend Tests | read before merge |
| API Types | read before merge |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean; role and login names only, no passwords or URLs with credentials.
- Fabricated data: none.
- Personal data: none.
- Destructive data changes: none in this PR. The planned `ALTER TABLE ... SET SCHEMA` (#4170) moves tables without
  dropping them, and the rollout is the owner's (#4173).

## Strengths
- Keeps `require_admin` as a second wall rather than replacing it.
- Fits AN-7's own plan for a narrow warehouse login, instead of contradicting it.
- Row-level security fails closed when the reader id isn't set.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The table grouping is from `api/models.py` and the migrations, not the live database; step 1 (#4169) confirms it, as
  the page says.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `docs/4168-…`, `Closes #4168`; follow-up steps filed as issues under SOC-2.1 |
| Conventional Commits | ✅ | |
| Docs | ✅ | `web_docs/docs/development/`, kebab-case, frontmatter |
| Decisions written down | ✅ | owner decision on the page, and dated on #4168 and #4171 |
| Cloud infrastructure | ✅ | nothing applied; Neon and production steps left to the owner |
| Others | n/a | |

## Test Coverage
Docs only; the Documentation Build checks the page and its links.

## Verdict
approve. Merge once the four required checks are green.
