---
pr: 5043
branch: docs/3408-drilled-payload-table
title: "docs(home): record drilled-state payload bytes and cold times (#3408)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
verdict: approve
---

# PR Review: docs(home): record drilled-state payload bytes and cold times (#3408)

## Summary
This closes the last #3408 Done-when line: a before/after table of payload bytes and cold time to first byte for Alabama and Georgia, measured on the local site. The code slices already landed in #3814 and #3831. The docs page now holds those measured figures and drops the "Still open" line. Verdict: approve.

## Scope of Change
- Files changed: 1 (+21 / -2, excluding generated files)
- Areas touched: web_docs
- Commits: 8b188f2bc docs(home): record drilled-state payload bytes and cold times
- Range reviewed: `d77d936c9..8b188f2bc`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. After figures match the 21 Dec 2026 local API measurements (`/tmp/3408-measure-cold2.json`). Before figures are the 12 Dec 2026 numbers already written on #3408.
- Personal data: clean
- Destructive data changes: clean

## Strengths
- Records identical URLs for Alabama and Georgia, plus the national bodies a drilled page used to download.
- States the site-point counts (Alabama 26, Georgia 75), so the optional SQL clustering line stays unused for a measured reason.
- Re-ran the existing #3408 tests: outcomes concurrency, drilled colour from the state's own read, and the state site-points query.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The docs build reported a pre-existing broken anchor on `/docs/guides/data-stories`. This PR did not introduce it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `docs/3408-drilled-payload-table`; PR closes #3408; issue has the four parts |
| Conventional Commits | yes | `docs(home): ...` |
| No fabricated data | yes | Table figures are measured |
| Docs | yes | Existing governed page under `web_docs/docs/development/` |
| Tests | yes | Docs-only change; existing slice tests re-run |

## Test Coverage
- `pytest tests/test_api_topic_outcomes.py`: 18 passed, 4 skipped
- vitest: 67 passed (`questionReads`, `sitePointsQuery`, `topicMapProps`, `useQuestionReads.layout`)
- `npx tsc --noEmit`: clean
- `cd web_docs && npm run build`: success
- Local measurement of the listed URLs on `localhost:8001`

## Verdict
approve. Merge when required CI is green and there is no conflict.
