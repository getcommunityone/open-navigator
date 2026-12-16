---
pr: 3886
branch: feat/2110-ballot-location-harness
title: "feat(ballot): add the known-answer test for ballot measure locations"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(ballot): add the known-answer test for ballot measure locations

## Summary
First slice of #2110: the matching, scoring and bar that decide whether a page is a state's or county's ballot-measure
location, as pure functions. No crawl, no tables, nothing served. The bar is written down before any result, as the
issue asks. Verdict: approve.

## Scope of Change
-  4 files changed, 375 insertions(+)
- Areas touched: packages (ingestion), web_docs
- Commits: 67054eca feat(ballot): add the known-answer test for ballot measure locations
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: none; the test pages are synthetic and stay in tests.
- Personal data: none. Destructive: none.

## Strengths
- A wrong year or a different measure type never matches; short titles can't match on words alone.
- Evidence passages are kept for every match.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `score` re-runs `match_case` per page for precision; fine for a few pages per scope.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #2110 |
| New Python in packages/ | Yes | |
| No paid compute | Yes | |
| Docs with the change | Yes | `ballot-measure-locations.md` |

## Test Coverage
9 tests passed locally.

## Verdict
approve.
