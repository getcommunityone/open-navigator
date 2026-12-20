---
pr: 4939
branch: fix/4938-analysis-id-guard-percent
title: "fix(llm): escape percent signs in the analysis id guard query"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve
---

# PR Review: fix(llm): escape percent signs in the analysis id guard query

## Summary
`ensure_analysis_id_sequence_above_event_marts` passed parameters with a query that held a literal `format('%I.%I', ...)`,
so psycopg2 raised `IndexError` on every call and both analysis loaders crashed before inserting. The PR doubles the
percent signs and makes the test's fake cursor apply parameters the way psycopg2 does, so the old query now fails the
tests. Verified on the local warehouse with `mogrify` and by reverting the source file (5 tests fail). Approve.

## Scope of Change
- Files changed: 2 (+4 / -1, excluding this review file)
- Areas touched: packages (llm)
- Commits:
  - a5184c45d fix(llm): escape percent signs in the analysis id guard query
  - fe4e17773 docs(pr-4939): auto-write rubric review [skip review]
- Range reviewed: `5cd8f508c..fe4e17773`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | read before merge |
| Backend Tests (Python) | read before merge |
| Documentation Build (Docusaurus) | read before merge |
| API Types (OpenAPI -> TypeScript) | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean.
- Personal data / privacy: clean.
- Nonprofit and neutral: clean.
- Destructive or bulky data changes: clean. The guard only raises a sequence; nothing is deleted.

## Strengths
- The test now fails for the whole class of bug (a stray `%` in a query with parameters), not just this one line.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None from this change. `ruff check` reports issues that were already in both files on `main` (ISC004, UP045, I001,
PYI034) on lines this PR doesn't touch.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #4938`; four parts; in Jira (SCRUM-2919) |
| Conventional Commits | Yes | With co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | Existing module |
| Docs | n/a | No behaviour or contract change beyond the fix |
| Tests | Yes | Regression: 5 of 6 fail on the old query |
| Shared libraries | Yes | `llm` guard tests run |

## Test Coverage
`pytest packages/llm/tests/test_analysis_id_guard_4841.py`: 6 passed; with the source file reverted, 5 failed. The
callers' own tests weren't run locally; Backend Tests in CI covers the package.

## Verdict
approve. Merge when the required checks are green.
