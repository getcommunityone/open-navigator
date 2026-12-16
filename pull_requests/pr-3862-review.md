---
pr: 3862
branch: feat/2927-zip-resolve-rule
title: "feat(lookup): resolve a ZIP from overlap rows, asking only when a layer splits"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(lookup): resolve a ZIP from overlap rows, asking only when a layer splits

## Summary
First slice of #2927: the owner's "ask only when it splits" rule as a pure function returning the contract's
`GET /api/lookup/zip/{zip}` body. It isn't wired to a route yet, so nothing served changes. Shares are passed through from
input rows, never invented, and an empty input gives an empty answer. Verdict: approve.

## Scope of Change
-  3 files changed, 242 insertions(+)
- Areas touched: api (new pure module), tests, web_docs
- Commits: 56438848 feat(lookup): resolve a ZIP from overlap rows, asking only when a layer splits
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: none (no route yet; test rows stay in tests). Personal data: none;
  the ZIP isn't stored. Destructive data changes: none.

## Strengths
- Matches the contract field names exactly; layer ordering is deterministic.
- Edge cases covered: exactly 95%, slivers, never a one-choice question.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #2927 |
| No fabricated data | Yes | shares from input only |
| Privacy (ZIP not stored) | Yes | pure function |
| Docs with the change | Yes | `zip-lookup-by-boundary.md` |

## Test Coverage
`tests/test_zip_lookup.py`: 15 passed locally.

## Verdict
approve.
